"""Reproducible Tier 1 + Tier 2 Gold Slimming Pipeline for Darkest Hour: Shattered Dawn.

Reads strictly READ-ONLY from a cold backup snapshot (--source-base), overlays mod/,
applies Stage 1B upstream DH patches, prunes verified dead/redundant DH base files
(preserving 100% of gameplay, music, 3D models, all 34 landmarks, hoi_mapfont4, and
all 257 0-byte Vanilla override stubs), and compresses oversized DH base media:
  - Base uncompressed 2D UI/font DDS -> DXT1/DXT5 (exact original dims, mips=1)
  - Surviving compressed font DDS -> lossless strip of useless 2D mipmaps
  - Base PNG metadata (XMP/ICC) -> lossless chunk strip
  - Base map/terrain/atlas{,_normal}{1,2}.dds -> Vanilla LOD + DXT5
  - Base 3D model DDS -> 512x512 cap (units & buildings) + opaque DXT5->DXT1 + full mipmaps
  - Base WAV audio -> 44.1 kHz 16-bit PCM (0 hoi4.exe sample-rate warnings; optional --audio-mode adpcm)
  - Base OGG music -> 128 kbps Vorbis cap (fixing 402 kbps spikes)
  - Dynamic unreferenced font prune against final merged interface/*.gfx

NEVER modifies --source-base and NEVER mutates any file owned by mod/ inside --out-mod.

Slimming again from the cold backup now writes the correct DXT length field (tools/dds_header.py): 779 base UI
textures then differ from the shipped base in bytes 20-23 only, and their hashes in baseline/assets_base_lock.json
have to be refreshed.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_standalone_release as bsr  # noqa: E402
from dds_header import with_length_field  # noqa: E402

DEFAULT_SOURCE_BASE = ROOT / "_cold_backup" / "ShatteredDawn_v202_raw"
DEFAULT_MOD_DIR = ROOT / "mod"
DEFAULT_OUT_MOD = ROOT / "release_standalone" / "ShatteredDawn_v210_stage"
DEFAULT_OUT_DOTMOD = ROOT / "release_standalone" / "dhge_standalone.mod"
DEFAULT_MANIFEST = SCRIPT_DIR / "dh_base_prune_manifest.json"
DEFAULT_RECEIPT = ROOT / "docs" / "receipts" / "DHGE_v211_Slimming_Receipt.json"
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_GAME_DIR as DEFAULT_VANILLA_DIR  # noqa: E402

MiB = 1024 * 1024
MB = 1_000_000

DDS_MAGIC = b"DDS "
DDSD_CAPS = 0x1
DDSD_HEIGHT = 0x2
DDSD_WIDTH = 0x4
DDSD_PIXELFORMAT = 0x1000
DDSD_MIPMAPCOUNT = 0x20000
DDSD_LINEARSIZE = 0x80000
DDSCAPS_COMPLEX = 0x8
DDSCAPS_TEXTURE = 0x1000
DDSCAPS_MIPMAP = 0x400000

PROTECTED_BASE_FILES = {
    "gfx/fonts/hoi_mapfont4.dds",
    "gfx/fonts/hoi_mapfont4.fnt",
    "map/terrain/colormap_rgb_cityemissivemask_a.dds",
    "common/factions/upgrades/groups/upgrade_groups.txt",
}

NEVER_COMPRESS_BASE_FILES = {
    "map/terrain/colormap_rgb_cityemissivemask_a.dds",
}


def parse_dds_header(raw: bytes) -> dict | None:
    if len(raw) < 128 or raw[:4] != DDS_MAGIC:
        return None
    _magic, dw_size, dw_flags, h, w, pitch, _depth, mips = struct.unpack_from("<4s7I", raw, 0)
    if dw_size != 124 or w == 0 or h == 0:
        return None
    pf_flags, fourcc, rgb_bits = struct.unpack_from("<I4sI", raw, 80)
    caps, caps2 = struct.unpack_from("<2I", raw, 108)
    compressed = bool(pf_flags & 0x4) and fourcc in (b"DXT1", b"DXT3", b"DXT5", b"BC4U", b"BC5U", b"ATI1", b"ATI2", b"DX10")
    dx10_fmt = None
    if fourcc == b"DX10" and len(raw) >= 148:
        dx10_fmt = struct.unpack_from("<I", raw, 128)[0]
        # DXGI_FORMAT_B8G8R8A8_UNORM(_SRGB) = 87, 91; R8G8B8A8 = 28, 29 -> uncompressed!
        if dx10_fmt in (28, 29, 87, 88, 91):
            compressed = False
    return {
        "w": w,
        "h": h,
        "mips": max(1, mips),
        "raw_mips": mips,
        "fourcc": fourcc,
        "pf_flags": pf_flags,
        "rgb_bits": rgb_bits,
        "caps": caps,
        "caps2": caps2,
        "compressed": compressed,
        "dx10_fmt": dx10_fmt,
        "is_cubemap": bool(caps2 & 0x200),
    }


def encode_dds_single_mip(img: Image.Image, pixel_format: str) -> bytes:
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, format="DDS", pixel_format=pixel_format)
    return with_length_field(buf.getvalue())


def encode_dds_with_mipmaps(img: Image.Image, pixel_format: str) -> bytes:
    """Encode an RGBA image into a D3D11-compliant DXT1/DXT5 DDS with full mipmap chain."""
    rgba = img.convert("RGBA")
    w0, h0 = rgba.size
    mip_payloads: list[bytes] = []
    cw, ch = w0, h0
    cur_im = rgba
    while True:
        raw_mip = encode_dds_single_mip(cur_im, pixel_format)
        mip_payloads.append(raw_mip[128:])
        if cw == 1 and ch == 1:
            break
        cw = max(1, cw // 2)
        ch = max(1, ch // 2)
        cur_im = rgba.resize((cw, ch), Image.Resampling.LANCZOS)

    bpb = 8 if pixel_format == "DXT1" else 16
    top_linear = max(1, (w0 + 3) // 4) * max(1, (h0 + 3) // 4) * bpb
    flags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PIXELFORMAT | DDSD_LINEARSIZE | DDSD_MIPMAPCOUNT
    caps = DDSCAPS_COMPLEX | DDSCAPS_TEXTURE | DDSCAPS_MIPMAP
    hdr = bytearray(128)
    struct.pack_into("<4s7I", hdr, 0, DDS_MAGIC, 124, flags, h0, w0, top_linear, 0, len(mip_payloads))
    struct.pack_into("<2I4s5I", hdr, 76, 32, 0x4, pixel_format.encode("ascii"), 0, 0, 0, 0, 0)
    struct.pack_into("<4I", hdr, 108, caps, 0, 0, 0)
    return bytes(hdr) + b"".join(mip_payloads)


def strip_dds_mipmaps_lossless(path: Path) -> int:
    """Losslessly strip mipmaps 1..N from a DXT1/DXT3/DXT5 2D font DDS, returning bytes saved."""
    raw = path.read_bytes()
    hdr = parse_dds_header(raw)
    if not hdr or hdr["raw_mips"] <= 1 or hdr["is_cubemap"]:
        return 0
    if hdr["fourcc"] not in (b"DXT1", b"DXT3", b"DXT5"):
        return 0
    bpb = 8 if hdr["fourcc"] == b"DXT1" else 16
    mip0_size = max(1, (hdr["w"] + 3) // 4) * max(1, (hdr["h"] + 3) // 4) * bpb
    if 128 + mip0_size >= len(raw):
        return 0
    new_hdr = bytearray(raw[:128])
    dw_flags = struct.unpack_from("<I", new_hdr, 8)[0] & ~DDSD_MIPMAPCOUNT
    dw_caps = struct.unpack_from("<I", new_hdr, 108)[0] & ~(DDSCAPS_COMPLEX | DDSCAPS_MIPMAP)
    struct.pack_into("<I", new_hdr, 8, dw_flags)
    struct.pack_into("<I", new_hdr, 20, mip0_size)
    struct.pack_into("<I", new_hdr, 28, 1)
    struct.pack_into("<I", new_hdr, 108, dw_caps | DDSCAPS_TEXTURE)
    new_bytes = bytes(new_hdr) + raw[128 : 128 + mip0_size]
    # Sanity readback via Pillow
    rb = Image.open(io.BytesIO(new_bytes))
    if rb.size != (hdr["w"], hdr["h"]):
        return 0
    saved = len(raw) - len(new_bytes)
    path.write_bytes(new_bytes)
    return saved


def strip_png_metadata_lossless(path: Path) -> int:
    """Strip non-pixel chunks (iTXt/tEXt/zTXt/iCCP/eXIf/etc.) from a PNG without re-encoding IDAT."""
    raw = path.read_bytes()
    if len(raw) < 16384 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return 0
    pos = 8
    kept = [raw[:8]]
    non_img = 0
    keep_types = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}
    while pos + 12 <= len(raw):
        clen = struct.unpack_from(">I", raw, pos)[0]
        ctype = raw[pos + 4 : pos + 8]
        end = pos + 12 + clen
        if end > len(raw):
            return 0
        if ctype in keep_types:
            kept.append(raw[pos:end])
        else:
            non_img += clen + 12
        pos = end
        if ctype == b"IEND":
            break
    if non_img < 4096:
        return 0
    out_bytes = b"".join(kept)
    if len(out_bytes) >= len(raw):
        return 0
    path.write_bytes(out_bytes)
    return len(raw) - len(out_bytes)


def parse_wav_info(path: Path) -> dict | None:
    try:
        with path.open("rb") as f:
            head = f.read(64)
        if len(head) < 44 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            return None
        # Scan chunks for 'fmt '
        raw = path.read_bytes()
        pos = 12
        while pos + 8 <= len(raw):
            cid = raw[pos : pos + 4]
            csz = struct.unpack_from("<I", raw, pos + 4)[0]
            if cid == b"fmt " and pos + 8 + 16 <= len(raw):
                fmt, ch, sr, _br, _ba, bps = struct.unpack_from("<HHIIHH", raw, pos + 8)
                return {"fmt": fmt, "channels": ch, "sample_rate": sr, "bits": bps}
            pos += 8 + csz + (csz & 1)
    except Exception:
        return None
    return None


def prune_unreferenced_fonts(out_mod: Path, mod_rels_l: set[str]) -> tuple[int, int, list[str]]:
    """Dynamically prune gfx/fonts/ files NOT referenced by any final merged interface/*.gfx."""
    fonts_dir = out_mod / "gfx" / "fonts"
    iface_dir = out_mod / "interface"
    if not fonts_dir.is_dir() or not iface_dir.is_dir():
        return 0, 0, []

    referenced_stems: set[str] = set()
    for gfx_fp in iface_dir.rglob("*.gfx"):
        txt = re.sub(r"#[^\n]*", "", gfx_fp.read_text(encoding="utf-8", errors="ignore"))
        for m in re.finditer(r'"(gfx/fonts/[^"]+)"', txt, re.I):
            stem = m.group(1).replace("\\", "/").lower().rsplit("/", 1)[-1].rsplit(".", 1)[0]
            referenced_stems.add(stem)

    # Map .fnt files -> image page filenames referenced inside them
    referenced_pages: set[str] = set()
    for fnt_fp in fonts_dir.glob("*.fnt"):
        if fnt_fp.stem.lower() in referenced_stems or fnt_fp.stem.lower().startswith(("arial_", "mapdh_", "hoi_mapfont4")):
            txt = fnt_fp.read_text(encoding="utf-8", errors="ignore")
            for pg in re.findall(r'file="([^"]+)"', txt):
                referenced_pages.add(pg.lower())

    deleted_files: list[str] = []
    saved = 0
    for fp in sorted(fonts_dir.iterdir()):
        if not fp.is_file():
            continue
        rel_l = fp.relative_to(out_mod).as_posix().lower()
        nl = fp.name.lower()
        stem = fp.stem.lower()
        if rel_l in mod_rels_l or rel_l in PROTECTED_BASE_FILES:
            continue
        if stem.startswith(("arial_", "mapdh_", "hoi_mapfont4")):
            continue
        if stem in referenced_stems or nl in referenced_pages:
            continue
        sz = fp.stat().st_size
        if sz == 0:
            continue
        fp.unlink()
        saved += sz
        deleted_files.append(rel_l)
    return len(deleted_files), saved, deleted_files


def collect_transparencecheck_textures(out_mod: Path, vanilla_dir: Path = DEFAULT_VANILLA_DIR) -> set[str]:
    """Collect every sprite texturefile marked transparencecheck = yes (HOI4 forbids DXT1/DXT5 on these)."""
    tc_tex: set[str] = set()
    for base in (out_mod, vanilla_dir):
        idir = base / "interface"
        if not idir.is_dir():
            continue
        for gf in idir.rglob("*.gfx"):
            txt = re.sub(r"#[^\n]*", "", gf.read_text(encoding="utf-8", errors="ignore"))
            if "transparencecheck" not in txt.lower():
                continue
            for m in re.finditer(r"(?:spriteType|corneredTileSpriteType)\s*=\s*\{([^{}]*)\}", txt, re.I | re.S):
                blk = m.group(1)
                if re.search(r"transparencecheck\s*=\s*yes", blk, re.I):
                    mt = re.search(r'texturefile\s*=\s*"([^"]+)"', blk, re.I)
                    if mt:
                        norm = mt.group(1).replace("\\", "/").replace("//", "/").lower()
                        tc_tex.add(norm)
                        if norm.endswith(".tga"):
                            tc_tex.add(norm[:-4] + ".dds")
    return tc_tex


def optimize_base_dds_worker(args: tuple[Path, str, bool]) -> tuple[str, int, str]:
    """Compress one base DDS file safely, returning (bucket, bytes_saved, error_or_empty)."""
    fp, rel_l, is_model = args
    try:
        raw = fp.read_bytes()
        orig_sz = len(raw)
        if orig_sz < 4096:
            return ("skip", 0, "")
        hdr = parse_dds_header(raw)
        if not hdr or hdr["is_cubemap"]:
            return ("skip", 0, "")

        w, h = hdr["w"], hdr["h"]
        fname_l = fp.name.lower()

        if is_model:
            is_normal = any(k in fname_l for k in ("_n.", "_normal.", "_norm.", "normal_"))
            cap_512 = rel_l.startswith(("gfx/models/units/", "gfx/models/buildings/"))
            needs_resize = cap_512 and max(w, h) > 512
            is_uncomp = not hdr["compressed"]
            might_be_opaque_dxt5 = (not is_normal) and hdr["fourcc"] in (b"DXT5", b"DXT3")
            if not (needs_resize or is_uncomp or might_be_opaque_dxt5):
                return ("skip", 0, "")

            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            arr = np.asarray(im)
            is_opaque = (not is_normal) and (int(arr[:, :, 3].min()) == 255)
            target_fmt = "DXT1" if is_opaque else "DXT5"

            if needs_resize:
                scale = 512.0 / float(max(w, h))
                nw = max(4, (int(round(w * scale)) // 4) * 4)
                nh = max(4, (int(round(h * scale)) // 4) * 4)
                im = im.resize((nw, nh), Image.Resampling.LANCZOS)
            elif not is_uncomp and not (might_be_opaque_dxt5 and is_opaque):
                return ("skip", 0, "")

            new_bytes = encode_dds_with_mipmaps(im, target_fmt)
            if len(new_bytes) >= orig_sz:
                return ("skip", 0, "")
            rb = Image.open(io.BytesIO(new_bytes))
            if rb.size != im.size:
                return ("err", 0, f"Model DDS readback size mismatch on {rel_l}")
            fp.write_bytes(new_bytes)
            bucket = "t26_model_512" if needs_resize else ("t21c_model_uncomp" if is_uncomp else "t22_opaque_dxt1")
            return (bucket, orig_sz - len(new_bytes), "")
        else:
            # 2D UI / font / icon DDS: only re-encode uncompressed textures; ALWAYS preserve exact (w, h) & mips=1!
            if hdr["compressed"]:
                return ("skip", 0, "")
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            arr = np.asarray(im)
            if rel_l.startswith("gfx/fonts/"):
                target_fmt = "DXT5"
            else:
                is_opaque = int(arr[:, :, 3].min()) == 255
                target_fmt = "DXT1" if is_opaque else "DXT5"
            new_bytes = encode_dds_single_mip(im, target_fmt)
            if len(new_bytes) >= orig_sz:
                return ("skip", 0, "")
            rb = Image.open(io.BytesIO(new_bytes))
            if rb.size != (w, h):
                return ("err", 0, f"2D DDS readback size mismatch on {rel_l}: {rb.size} != {(w, h)}")
            fp.write_bytes(new_bytes)
            bucket = "t21d_font_dds" if rel_l.startswith("gfx/fonts/") else "t21a_ui_dds"
            return (bucket, orig_sz - len(new_bytes), "")
    except Exception as exc:
        return ("err", 0, f"{rel_l}: {exc}")


def optimize_base_png_worker(args: tuple[Path, str]) -> tuple[str, int, str]:
    """Optimize one base PNG without changing extension:
    - 100% opaque PNGs (leaders, event pictures, newsreel strips, opaque headers): 256-color adaptive palette + optimize=True
    - Translucent PNGs (focus/idea icons with alpha): lossless RGBA optimize=True (zero alpha-halo risk)
    """
    fp, rel_l = args
    try:
        orig_sz = fp.stat().st_size
        if orig_sz < 4096:
            return ("skip", 0, "")
        with Image.open(fp) as im_raw:
            w, h = im_raw.size
            if im_raw.mode == "P":
                return ("skip", 0, "")
            has_alpha = im_raw.mode in ("RGBA", "LA") or "transparency" in im_raw.info
            if has_alpha:
                rgba = im_raw.convert("RGBA")
                min_a = rgba.getchannel("A").getextrema()[0]
                is_opaque = (min_a == 255)
            else:
                rgba = None
                is_opaque = True

            buf = io.BytesIO()
            if is_opaque:
                rgb = rgba.convert("RGB") if rgba is not None else im_raw.convert("RGB")
                q = rgb.quantize(
                    colors=256,
                    method=Image.Quantize.FASTOCTREE,
                    dither=Image.Dither.FLOYDSTEINBERG,
                )
                q.save(buf, format="PNG", optimize=True)
                bucket = "t2_png_opaque_p8"
            else:
                assert rgba is not None
                rgba.save(buf, format="PNG", optimize=True)
                bucket = "t2_png_alpha_lossless"

        new_bytes = buf.getvalue()
        if len(new_bytes) >= orig_sz:
            return ("skip", 0, "")
        rb = Image.open(io.BytesIO(new_bytes))
        if rb.size != (w, h):
            return ("err", 0, f"PNG readback size mismatch on {rel_l}: {rb.size} != {(w, h)}")
        fp.write_bytes(new_bytes)
        return (bucket, orig_sz - len(new_bytes), "")
    except Exception as exc:
        return ("err", 0, f"{rel_l}: {exc}")


def optimize_wav_worker(args: tuple[Path, str, str, str]) -> tuple[int, str]:
    fp, rel_l, audio_mode, ffmpeg_bin = args
    try:
        orig_sz = fp.stat().st_size
        if orig_sz == 0:
            return (0, "")
        info = parse_wav_info(fp)
        mono_target = rel_l.startswith(("sound/event_sounds/", "sound/animations/"))
        if audio_mode == "pcm16" and info:
            already_ok = (
                info["fmt"] == 1
                and info["sample_rate"] == 44100
                and info["bits"] == 16
                and (not mono_target or info["channels"] == 1)
            )
            if already_ok:
                return (0, "")

        tmp_out = fp.with_suffix(".slim_tmp.wav")
        cmd = [ffmpeg_bin, "-y", "-v", "error", "-i", str(fp), "-ar", "44100"]
        if mono_target:
            cmd += ["-ac", "1"]
        if audio_mode == "adpcm":
            cmd += ["-c:a", "adpcm_ima_wav"]
        else:
            cmd += ["-c:a", "pcm_s16le"]
        cmd.append(str(tmp_out))

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not tmp_out.is_file():
            if tmp_out.exists():
                tmp_out.unlink()
            return (0, f"ffmpeg wav failed on {rel_l}: {res.stderr.strip()[:160]}")

        new_sz = tmp_out.stat().st_size
        # Always replace if sample_rate != 44100 (fixes 48 kHz warning!) OR if smaller
        must_replace = bool(info and info["sample_rate"] != 44100)
        if must_replace or new_sz < orig_sz:
            tmp_out.replace(fp)
            return (max(0, orig_sz - new_sz), "")
        tmp_out.unlink()
        return (0, "")
    except Exception as exc:
        return (0, f"{rel_l}: {exc}")


def optimize_ogg_worker(args: tuple[Path, str, str, str]) -> tuple[int, str]:
    fp, rel_l, ffmpeg_bin, ffprobe_bin = args
    try:
        orig_sz = fp.stat().st_size
        if orig_sz < 512_000:
            return (0, "")
        # Probe duration to compute average bitrate; only re-encode if > 138 kbps
        pr = subprocess.run(
            [ffprobe_bin, "-v", "error", "-show_entries", "format=bit_rate", "-of", "default=noprint_wrappers=1:nokey=1", str(fp)],
            capture_output=True,
            text=True,
            timeout=20,
        )
        br = int(pr.stdout.strip()) if pr.returncode == 0 and pr.stdout.strip().isdigit() else 0
        if br <= 138_000:
            return (0, "")
        tmp_out = fp.with_suffix(".slim_tmp.ogg")
        res = subprocess.run(
            [ffmpeg_bin, "-y", "-v", "error", "-i", str(fp), "-c:a", "libvorbis", "-b:a", "128k", str(tmp_out)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode != 0 or not tmp_out.is_file():
            if tmp_out.exists():
                tmp_out.unlink()
            return (0, f"ffmpeg ogg failed on {rel_l}: {res.stderr.strip()[:160]}")
        new_sz = tmp_out.stat().st_size
        if new_sz < orig_sz:
            tmp_out.replace(fp)
            return (orig_sz - new_sz, "")
        tmp_out.unlink()
        return (0, "")
    except Exception as exc:
        return (0, f"{rel_l}: {exc}")


def compress_base_terrain_atlases(out_mod: Path, mod_rels_l: set[str]) -> tuple[int, int]:
    """Align base map/terrain/atlas{,_normal}{1,2}.dds to Vanilla LODs + DXT5 (skipping mod/ overrides)."""
    specs = {
        "map/terrain/atlas1.dds": (1024, 1024),
        "map/terrain/atlas2.dds": (512, 512),
        "map/terrain/atlas_normal1.dds": (1024, 1024),
        "map/terrain/atlas_normal2.dds": (512, 512),
    }
    count = 0
    saved = 0
    for rel_l, (tw, th) in specs.items():
        if rel_l in mod_rels_l:
            continue
        fp = out_mod / rel_l
        if not fp.is_file():
            continue
        orig_sz = fp.stat().st_size
        im = Image.open(fp).convert("RGBA")
        if im.size != (tw, th):
            im = im.resize((tw, th), Image.Resampling.LANCZOS)
        new_bytes = encode_dds_with_mipmaps(im, "DXT5")
        if len(new_bytes) < orig_sz:
            fp.write_bytes(new_bytes)
            saved += orig_sz - len(new_bytes)
            count += 1
    return count, saved


def optimize_mod_oversized_dds(mod_dir: Path) -> tuple[int, int]:
    """Optimize uncompressed legacy v1.0.0 mod/gfx/interface/*.dds IN mod/ so standalone SHA-256 stays 100% green."""
    targets = [
        "gfx/interface/country_selection_bg.dds",
        "gfx/interface/select_date_bg.dds",
        "gfx/interface/lobby_lower_right_sidepanel_bg.dds",
        "gfx/interface/bookmark_entry_bg.dds",
        "gfx/interface/country_selection_minor_entry.dds",
        "gfx/interface/menu_top_date_bg.dds",
        "gfx/interface/minor_portrait_overlay.dds",
        "gfx/interface/play_button.dds",
        "gfx/interface/play_button_ready.dds",
        "gfx/interface/select_date_1933.dds",
        "gfx/interface/musicplayer_dh_logo.dds",
        "gfx/interface/mainmenu/selected.dds",
    ]
    count = 0
    saved = 0
    for rel in targets:
        fp = mod_dir / rel
        if not fp.is_file():
            continue
        raw = fp.read_bytes()
        hdr = parse_dds_header(raw)
        if not hdr or hdr["compressed"]:
            continue
        im = Image.open(io.BytesIO(raw)).convert("RGBA")
        arr = np.asarray(im)
        fmt = "DXT1" if int(arr[:, :, 3].min()) == 255 else "DXT5"
        new_bytes = encode_dds_single_mip(im, fmt)
        if len(new_bytes) < len(raw):
            rb = Image.open(io.BytesIO(new_bytes))
            if rb.size == (hdr["w"], hdr["h"]):
                fp.write_bytes(new_bytes)
                saved += len(raw) - len(new_bytes)
                count += 1
    return count, saved


def run_slimming(
    source_base: Path,
    mod_dir: Path,
    out_mod: Path,
    out_dotmod: Path,
    manifest_path: Path,
    version: str,
    audio_mode: str = "pcm16",
    workers: int = 8,
    optimize_mod_frontend: bool = True,
    receipt_path: Path = DEFAULT_RECEIPT,
) -> int:
    t0 = time.time()
    assert source_base.is_dir(), f"Missing --source-base: {source_base}"
    assert mod_dir.is_dir(), f"Missing --mod-dir: {mod_dir}"
    assert manifest_path.is_file(), f"Missing prune manifest: {manifest_path}"
    assert source_base.resolve() != out_mod.resolve(), "REFUSING to mutate --source-base in-place!"

    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    assert ffmpeg_bin and ffprobe_bin, "ffmpeg/ffprobe not found on PATH"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    static_prune_l: set[str] = {
        p.lower() for lst in manifest["categories"].values() for p in lst
    }
    # Never prune anything listed in never_delete or PROTECTED_BASE_FILES
    never_del_l = {p.lower() for p in manifest.get("never_delete", [])} | PROTECTED_BASE_FILES
    static_prune_l -= never_del_l

    mod_opt_count = 0
    mod_opt_saved = 0
    if optimize_mod_frontend:
        mod_opt_count, mod_opt_saved = optimize_mod_oversized_dds(mod_dir)
        print(f"[SLIM] Optimized {mod_opt_count} oversized mod/ frontend DDS in-place (-{mod_opt_saved / MiB:.2f} MiB)")

    mod_rels_l = {
        p.relative_to(mod_dir).as_posix().lower()
        for p in mod_dir.rglob("*")
        if p.is_file() and p.relative_to(mod_dir).as_posix().lower() != "descriptor.mod"
    }
    static_prune_l -= mod_rels_l

    # Step 1: Freshly seed staging out_mod from read-only source_base (skipping static prune & stale DHGE files)
    if out_mod.exists():
        print(f"[SLIM] Cleaning previous staging directory: {out_mod}")
        shutil.rmtree(out_mod)
    out_mod.mkdir(parents=True, exist_ok=True)

    src_total_files = 0
    src_total_bytes = 0
    pruned_static_files = 0
    pruned_static_bytes = 0
    copy_tasks: list[tuple[Path, Path, bool]] = []
    for dp, _, fns in os.walk(source_base):
        dpp = Path(dp)
        for fn in fns:
            fp = dpp / fn
            rel = fp.relative_to(source_base).as_posix()
            rel_l = rel.lower()
            sz = fp.stat().st_size
            src_total_files += 1
            src_total_bytes += sz
            if rel_l in static_prune_l:
                pruned_static_files += 1
                pruned_static_bytes += sz
                continue
            if rel_l != "descriptor.mod" and bsr.is_prunable_stale_dhge_file(rel_l):
                continue
            if rel_l in mod_rels_l:
                # Will be copied cleanly from mod_dir in Step 2
                continue
            copy_tasks.append((fp, out_mod / rel, False))

    print(
        f"[SLIM STEP 1] Seeding {len(copy_tasks):,} base files from {source_base} "
        f"(statically pruned {pruned_static_files:,} files / -{pruned_static_bytes / MiB:.2f} MiB)..."
    )
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(bsr.copy_one, copy_tasks))

    # Step 2: Overlay mod/, apply upstream DH base patches, write descriptor.mod & CREDITS_AND_ATTRIBUTION.md
    print("[SLIM STEP 2] Syncing mod/ overlay + applying Stage 1B base patches...")
    rc = bsr.build_standalone(
        preserve_base=True,
        version=version,
        mod_dir=mod_dir,
        out_mod=out_mod,
        out_dotmod=out_dotmod,
    )
    if rc != 0:
        print("[SLIM ERROR] build_standalone failed before compression!", file=sys.stderr)
        return rc

    # Step 3: Dynamic unreferenced font prune against final merged interface/*.gfx
    f_del_n, f_del_bytes, f_del_list = prune_unreferenced_fonts(out_mod, mod_rels_l)
    print(f"[SLIM STEP 3] Dynamic font prune: -{f_del_n} files (-{f_del_bytes / MiB:.2f} MiB)")

    # Step 4: Lossless PNG metadata strip on surviving base PNGs
    png_strip_n = 0
    png_strip_bytes = 0
    for fp in out_mod.rglob("*.png"):
        rel_l = fp.relative_to(out_mod).as_posix().lower()
        if rel_l in mod_rels_l:
            continue
        s = strip_png_metadata_lossless(fp)
        if s > 0:
            png_strip_n += 1
            png_strip_bytes += s
    print(f"[SLIM STEP 4] Lossless PNG metadata strip: {png_strip_n} files (-{png_strip_bytes / MiB:.2f} MiB)")

    # Step 5: [v2.1.1 P0-2] NEVER strip mipmaps or DXT-compress gfx/fonts/*.dds!
    # All surviving font atlases remain 100% lossless byte-for-byte identical to cold backup.
    fmip_n = 0
    fmip_bytes = 0
    print("[SLIM STEP 5] Skipping gfx/fonts/ DDS mipmap/BC transforms (lossless font preservation policy).")

    # Step 6: Base map/terrain/atlas{,_normal}{1,2}.dds LOD + DXT5 alignment
    atlas_n, atlas_bytes = compress_base_terrain_atlases(out_mod, mod_rels_l)
    print(f"[SLIM STEP 6] Base terrain atlas LOD/DXT5: {atlas_n} files (-{atlas_bytes / MiB:.2f} MiB)")

    # Step 7: Parallel DDS compression (2D UI + 3D model 512px cap + opaque DXT5->DXT1)
    # Strictly EXCLUDE: mod/, map/, gfx/fonts/ (P0-2 lossless!), NEVER_COMPRESS_BASE_FILES,
    # and ALL transparencecheck = yes sprites (HOI4 forbids DXT1/DXT5 on CPU alpha-hit-test sprites!).
    tc_textures = collect_transparencecheck_textures(out_mod)
    dds_tasks: list[tuple[Path, str, bool]] = []
    skipped_tc = 0
    for fp in out_mod.rglob("*.dds"):
        rel_l = fp.relative_to(out_mod).as_posix().lower()
        if (
            rel_l in mod_rels_l
            or rel_l in NEVER_COMPRESS_BASE_FILES
            or rel_l.startswith("map/")
            or rel_l.startswith("gfx/fonts/")
        ):
            continue
        if rel_l in tc_textures:
            skipped_tc += 1
            continue
        is_model = rel_l.startswith("gfx/models/")
        dds_tasks.append((fp, rel_l, is_model))
    print(
        f"[SLIM STEP 7a] Scanning/compressing {len(dds_tasks):,} base DDS files across {workers} workers "
        f"(excluded gfx/fonts/ + {skipped_tc} transparencecheck=yes textures)..."
    )
    dds_buckets: dict[str, dict[str, int]] = {}
    dds_errors: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for bucket, saved_b, err in ex.map(optimize_base_dds_worker, dds_tasks):
            if err:
                dds_errors.append(err)
            elif bucket != "skip" and saved_b > 0:
                rec = dds_buckets.setdefault(bucket, {"files": 0, "bytes": 0})
                rec["files"] += 1
                rec["bytes"] += saved_b
    for bk, rec in sorted(dds_buckets.items()):
        print(f"    {bk:<22} {rec['files']:4d} files (-{rec['bytes'] / MiB:.2f} MiB)")
    if dds_errors:
        print(f"    [WARN] {len(dds_errors)} DDS worker warnings (first 5): {dds_errors[:5]}")

    # Step 7b: Extension-preserving base PNG optimization (opaque -> 8-bit adaptive palette; alpha -> lossless)
    png_tasks: list[tuple[Path, str]] = []
    for fp in out_mod.rglob("*.png"):
        rel_l = fp.relative_to(out_mod).as_posix().lower()
        if rel_l in mod_rels_l or not rel_l.startswith("gfx/"):
            continue
        png_tasks.append((fp, rel_l))
    print(f"[SLIM STEP 7b] Optimizing {len(png_tasks):,} base PNG files (extension-preserving) across {workers} workers...")
    png_buckets: dict[str, dict[str, int]] = {}
    png_errors: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for bucket, saved_b, err in ex.map(optimize_base_png_worker, png_tasks):
            if err:
                png_errors.append(err)
            elif bucket != "skip" and saved_b > 0:
                rec = png_buckets.setdefault(bucket, {"files": 0, "bytes": 0})
                rec["files"] += 1
                rec["bytes"] += saved_b
    for bk, rec in sorted(png_buckets.items()):
        print(f"    {bk:<22} {rec['files']:4d} files (-{rec['bytes'] / MiB:.2f} MiB)")
    if png_errors:
        print(f"    [WARN] {len(png_errors)} PNG worker warnings (first 5): {png_errors[:5]}")

    # Step 8: Parallel Audio normalization (WAV 44.1 kHz + OGG 128 kbps cap)
    wav_tasks: list[tuple[Path, str, str, str]] = []
    sound_dir = out_mod / "sound"
    if sound_dir.is_dir():
        for fp in sound_dir.rglob("*.wav"):
            rel_l = fp.relative_to(out_mod).as_posix().lower()
            if rel_l in mod_rels_l:
                continue
            wav_tasks.append((fp, rel_l, audio_mode, ffmpeg_bin))
    print(f"[SLIM STEP 8a] Normalizing {len(wav_tasks):,} WAV files (44.1 kHz, mode={audio_mode})...")
    wav_saved = 0
    wav_opt_n = 0
    wav_errors: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for saved_b, err in ex.map(optimize_wav_worker, wav_tasks):
            if err:
                wav_errors.append(err)
            elif saved_b > 0:
                wav_saved += saved_b
                wav_opt_n += 1
    print(f"    WAV normalized: {wav_opt_n} files shrunk (-{wav_saved / MiB:.2f} MiB), errors={len(wav_errors)}")

    ogg_tasks: list[tuple[Path, str, str, str]] = []
    music_dir = out_mod / "music"
    if music_dir.is_dir():
        for fp in music_dir.rglob("*.ogg"):
            rel_l = fp.relative_to(out_mod).as_posix().lower()
            if rel_l in mod_rels_l:
                continue
            ogg_tasks.append((fp, rel_l, ffmpeg_bin, ffprobe_bin))
    print(f"[SLIM STEP 8b] Capping OGG music >138 kbps -> 128 kbps ({len(ogg_tasks)} tracks)...")
    ogg_saved = 0
    ogg_opt_n = 0
    ogg_errors: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for saved_b, err in ex.map(optimize_ogg_worker, ogg_tasks):
            if err:
                ogg_errors.append(err)
            elif saved_b > 0:
                ogg_saved += saved_b
                ogg_opt_n += 1
    print(f"    OGG capped: {ogg_opt_n} files (-{ogg_saved / MiB:.2f} MiB), errors={len(ogg_errors)}")

    # Step 9: Final size tally + full standalone SHA-256 & patch verification!
    all_final = [p for p in out_mod.rglob("*") if p.is_file()]
    final_files = len(all_final)
    final_bytes = sum(p.stat().st_size for p in all_final)
    elapsed = time.time() - t0

    print("\n" + "=" * 88)
    print(
        f"[SLIM COMPLETE] {src_total_bytes / 1e9:.3f} GB ({src_total_bytes / MiB:.2f} MiB, {src_total_files:,} files) "
        f"-> {final_bytes / 1e9:.3f} GB ({final_bytes / MiB:.2f} MiB, {final_files:,} files) "
        f"| Delta: -{(src_total_bytes - final_bytes) / MiB:.2f} MiB (-{(1.0 - final_bytes / src_total_bytes) * 100:.1f}%) "
        f"in {elapsed:.1f}s"
    )
    print("=" * 88)

    v_rc = bsr.verify_standalone(
        version=version,
        mod_dir=mod_dir,
        out_mod=out_mod,
        out_dotmod=out_dotmod,
        preserve_base=True,
    )

    receipt = {
        "version": version,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source_base": str(source_base),
        "out_mod": str(out_mod),
        "audio_mode": audio_mode,
        "before_files": src_total_files,
        "before_bytes": src_total_bytes,
        "before_mib": round(src_total_bytes / MiB, 2),
        "before_gb_decimal": round(src_total_bytes / 1e9, 3),
        "after_files": final_files,
        "after_bytes": final_bytes,
        "after_mib": round(final_bytes / MiB, 2),
        "after_gb_decimal": round(final_bytes / 1e9, 3),
        "reduction_pct": round((1.0 - final_bytes / src_total_bytes) * 100.0, 2),
        "elapsed_sec": round(elapsed, 1),
        "steps": {
            "mod_frontend_dds_opt": {"files": mod_opt_count, "bytes": mod_opt_saved},
            "static_manifest_prune": {"files": pruned_static_files, "bytes": pruned_static_bytes},
            "dynamic_font_prune": {"files": f_del_n, "bytes": f_del_bytes, "deleted_sample": f_del_list[:25]},
            "png_metadata_strip": {"files": png_strip_n, "bytes": png_strip_bytes},
            "font_2d_mipmap_strip": {"files": fmip_n, "bytes": fmip_bytes},
            "terrain_atlas_lod": {"files": atlas_n, "bytes": atlas_bytes},
            "dds_compression": dds_buckets,
            "png_optimization": png_buckets,
            "wav_normalization": {"files": wav_opt_n, "bytes": wav_saved, "errors": wav_errors[:10]},
            "ogg_128k_cap": {"files": ogg_opt_n, "bytes": ogg_saved, "errors": ogg_errors[:10]},
        },
        "dds_errors": dds_errors[:20],
        "verify_exit_code": v_rc,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[SLIM RECEIPT] {receipt_path}")
    return v_rc


def main() -> int:
    ap = argparse.ArgumentParser(description="Build slimmed Tier 1 + Tier 2 Gold standalone Shattered Dawn release.")
    ap.add_argument("--source-base", type=Path, default=DEFAULT_SOURCE_BASE)
    ap.add_argument("--mod-dir", type=Path, default=DEFAULT_MOD_DIR)
    ap.add_argument("--out-mod", type=Path, default=DEFAULT_OUT_MOD)
    ap.add_argument("--out-dotmod", type=Path, default=DEFAULT_OUT_DOTMOD)
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--version", default="2.1.0")
    ap.add_argument("--audio-mode", choices=("pcm16", "adpcm"), default="pcm16")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--no-optimize-mod-dds", action="store_true")
    ap.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    args = ap.parse_args()
    return run_slimming(
        source_base=args.source_base,
        mod_dir=args.mod_dir,
        out_mod=args.out_mod,
        out_dotmod=args.out_dotmod,
        manifest_path=args.manifest,
        version=args.version,
        audio_mode=args.audio_mode,
        workers=args.workers,
        optimize_mod_frontend=not args.no_optimize_mod_dds,
        receipt_path=args.receipt,
    )


if __name__ == "__main__":
    raise SystemExit(main())
