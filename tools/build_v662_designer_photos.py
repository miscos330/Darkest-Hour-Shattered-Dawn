#!/usr/bin/env python3
"""Turn two colour drawings into sepia pictures, so that they match the photographs beside them in the designer.

    python -X utf8 tools/build_v662_designer_photos.py [--check]
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

FOLDER = Path(__file__).resolve().parents[1] / "mod/gfx/interface/technologies"
SIZE = (157, 76)  # as the other vehicle pictures
DARK, LIGHT = (28, 20, 10), (240, 226, 188)  # shadows and sky of the photographs
# drawing -> picture, brightness of the background at its top and bottom edge, share of the height that is ground
PICTURES = {
    "DHGE_v500/dhge_spg_equipment_1958.dds": ("DHGE_v662/dhge_photo_spg_1958.dds", (225, 245), 0.30),
    "DHGE_v500/DHGE_Variable_Sweep_Fighter_1967.dds": ("DHGE_v662/dhge_photo_sweep_wing_fighter_1967.dds", (195, 240), 0.0),
}


def photo(drawing: Path, sky: tuple[int, int], ground: float) -> Image.Image:
    grain = random.Random(1967)
    width, height = SIZE
    horizon = round(height * (1 - ground))
    back = Image.new("L", SIZE)
    for y in range(height):
        shade = sky[0] + (sky[1] - sky[0]) * y / max(1, horizon - 1) if y < horizon else 120 - 40 * (y - horizon) / (height - horizon)
        for x in range(width):
            back.putpixel((x, y), round(shade))
    back = back.filter(ImageFilter.GaussianBlur(1.2))

    source = Image.open(drawing).convert("RGBA")
    source = source.crop(source.getchannel("A").getbbox())
    source.thumbnail((width - 10, height - 8), Image.LANCZOS)
    grey = ImageOps.autocontrast(source.convert("L"), cutoff=1).point(lambda v: v * v / 255 * 0.85)
    at = ((width - source.width) // 2, height - source.height - 6 if ground else (height - source.height) // 2)
    back.paste(grey, at, source.getchannel("A"))
    back = Image.frombytes("L", SIZE, bytes(max(0, min(255, round(v + grain.gauss(0, 4)))) for v in back.tobytes()))
    return ImageOps.colorize(back.filter(ImageFilter.GaussianBlur(0.35)), DARK, LIGHT).convert("RGBA")


def main(argv: list[str]) -> int:
    stale = []
    for drawing, (target, sky, ground) in PICTURES.items():
        image, path = photo(FOLDER / drawing, sky, ground), FOLDER / target
        if "--check" in argv:
            if not path.is_file() or Image.open(path).convert("RGBA").tobytes() != image.tobytes():
                stale.append(target)
        else:
            path.parent.mkdir(exist_ok=True)
            image.save(path)
    print("not up to date: " + ", ".join(stale) if stale else "up to date")
    return 1 if stale else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
