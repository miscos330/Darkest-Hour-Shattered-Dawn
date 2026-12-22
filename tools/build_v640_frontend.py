"""Build native frontend panels, sprite strips and language-neutral bookmark years."""
from math import cos, sin, pi
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "mod/gfx/interface"
YEARS = (1933, 1938, 1946, 1950)
GOLD = "#d7b477"
EDGE = "#867555"
INK = "#253138"


def panel(w, h, color=(26, 40, 47)):
    y, x = np.mgrid[:h, :w]
    level = 7 - 9 * y / h - 4 * x / w + np.random.default_rng(1933).normal(0, 1.7, (h, w))
    im = Image.fromarray(np.uint8(np.clip(level[:, :, None] + color, 0, 255))).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), outline=EDGE)
    d.line((1, 1, w - 2, 1), "#516061")
    return im, d


def compass(d, x, y, r, color):
    for radius in (r, r - 4):
        d.ellipse((x - radius, y - radius, x + radius, y + radius), outline=color)
    for i in range(8):
        a = i * pi / 4
        k = r if i % 2 == 0 else r * .57
        tip = x + cos(a) * k, y + sin(a) * k
        d.polygon([(x, y), tip, (x - sin(a) * r * .16, y + cos(a) * r * .16)], color)
        d.line([tip, (x + sin(a) * r * .16, y - cos(a) * r * .16)], color)


def year_card(year):
    color = {1933: (69, 53, 41), 1938: (44, 48, 58), 1946: (37, 63, 65), 1950: (56, 43, 53)}[year]
    im, d = panel(260, 72, color)
    d.line((15, 12, 15, 59), GOLD, 2)
    for i in range(5):
        d.line((172, 17 + i * 9, 242, 17 + i * 9), "#746655")
    if year == 1933:
        for i in range(13):
            a = pi * i / 12
            d.line([(208 + cos(a) * j, 49 - sin(a) * j) for j in (19, 34)], GOLD)
        d.pieslice((193, 34, 223, 64), 180, 360, GOLD)
        d.line((174, 49, 242, 49), GOLD, 2)
    elif year == 1938:
        d.arc((183, 13, 233, 53), 200, 340, GOLD, 6)
        for x in (178, 224):
            d.rounded_rectangle((x, 27, x + 14, 37), 3, GOLD)
        d.line((185, 38, 185, 50, 201, 50), GOLD, 2)
        d.line((217, 50, 242, 50), GOLD, 2)
        for x, side in ((202, 1), (216, -1)):
            for y in (46, 50, 54):
                d.line((x, 50, x + 4 * side, y), GOLD)
    elif year == 1946:
        for r in (10, 20, 24):
            d.ellipse((208 - r, 12, 208 + r, 60), outline=GOLD)
        d.ellipse((184, 27, 232, 45), outline=GOLD)
        d.line((184, 36, 232, 36), GOLD)
    else:
        for i in range(3):
            a = pi * i / 3
            d.line([(208 + 29*cos(t)*cos(a) - 9*sin(t)*sin(a),
                     36 + 29*cos(t)*sin(a) + 9*sin(t)*cos(a)) for t in np.linspace(0, 2*pi, 100)], GOLD)
        d.ellipse((205, 33, 211, 39), fill=GOLD)
    for name in ("georgiab.ttf", "DejaVuSerif-Bold.ttf"):
        try:
            font = ImageFont.truetype(name, 41)
            break
        except OSError:
            continue
    else:
        font = ImageFont.load_default(size=41)
    d.text((86, 34), str(year), font=font, anchor="mm", fill="#f7e6c1")
    return im


def write_year(year, dest):
    year_card(year).save(dest, format="DDS")


def build():
    out = ROOT / "DHGE_frontend"
    for year in YEARS:
        write_year(year, ROOT / f"DHGE_select_date_{year}.dds")

    im, d = panel(1020, 466)
    d.line((31, 66, 989, 66), EDGE)
    d.line((31, 392, 989, 392), EDGE)
    d.rectangle((328, 90, 985, 367), "#142127", "#485656")
    d.line((353, 151, 958, 151), "#645e4e")
    compass(d, 924, 314, 39, "#344247")
    d.line((352, 328, 850, 328), "#414a49")
    im.save(out / "DHGE_select_date_bg.png")

    im, d = panel(1225, 674)
    d.line((24, 61, 1201, 61), EDGE)
    d.line((24, 610, 1201, 610), EDGE)
    for left, right in ((20, 408), (422, 802), (816, 1204)):
        d.rectangle((left, 316, right, 597), "#142127", "#485656")
        d.rectangle((left + 1, 317, right - 1, 353), "#343f40")
        d.line((left + 1, 354, right - 1, 354), EDGE)
    d.line((444, 462, 779, 462), "#465152")
    im.save(out / "DHGE_country_selection_bg.png")

    for kind, w, h in (("country_card_frame", 126, 116), ("minor_card_frame", 138, 74),
                       ("bookmark_entry_bg", 262, 74)):
        im = Image.new("RGBA", (2*w, h))
        d = ImageDraw.Draw(im)
        for x in (0, w):
            accent = GOLD if x else "#647476"
            if kind != "bookmark_entry_bg":
                d.rectangle((x, 0, x+w-1, h-1), "#493a2b" if x else "#111e25")
            d.rectangle((x, 0, x+w-1, h-1), outline=accent, width=2 if x else 1)
            if kind == "country_card_frame":
                d.rectangle((x+11, 2, x+114, 5), GOLD if x else EDGE)
                d.polygon([(x+20, 6), (x+105, 6), (x+105, 60), (x+63, 63), (x+20, 60)],
                          fill="#98613d" if x else "#605747")
            if x:
                d.rectangle((x, h-4, x+w-1, h-1), GOLD)
        im.save(out / f"DHGE_{kind}.png")
    im, d = panel(86, 56, (23, 34, 40))
    compass(d, 43, 28, 24, GOLD)
    im.save(out / "DHGE_other_countries_card.png")

    for kind, color in (("fe_btn_primary", (143, 57, 43)), ("fe_btn_std", (48, 65, 73)),
                        ("lobby_card_bg", (28, 43, 50)), ("settings", (20, 31, 38)),
                        ("lobby_date", (26, 41, 48))):
        w, h = {"settings": (598, 576), "lobby_date": (598, 73),
                "lobby_card_bg": (192, 192)}.get(kind, (221, 34))
        im, d = panel(w, h, color)
        if kind == "settings":
            d.line((298, 16, 298, 477), "#4d5859")
            d.line((15, 492, 583, 492), EDGE)
            d.line((315, 301, 565, 301), EDGE)
        elif kind == "fe_btn_primary":
            d.line((1, 1, w-2, 1), "#bb7761")
        im.save(out / f"DHGE_{kind}.png")


if __name__ == "__main__":
    build()
