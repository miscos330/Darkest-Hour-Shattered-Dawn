"""Build the accented Latin letters of the story windows for the non-Chinese interface.

The story windows use the fonts Typewriter_14 and Typewriter_18. Their plain letters come from the Chinese fonts
kkklx_16 and kkklx_18, which hold u-umlaut only as a letter one Chinese character wide and o-umlaut not at all, so
"Fuehrer" and "Goering" with umlauts fell apart. This writes gfx/fonts/DHGE_latin_ext_{16,18}.{fnt,dds}: the accented
letters, quotes and dashes, drawn from Liberation Sans (tools/fonts, SIL Open Font License) in the size and on the
baseline of kkklx, each as wide as its plain letter there. The overrides at the end of interface/_Fonts.gfx put them
first, for every language but Chinese, Japanese and Korean. A letter that Liberation Sans lacks is left to the old fonts.

    python -X utf8 tools/build_latin_ext_font.py           write the four files
    python -X utf8 tools/build_latin_ext_font.py --check   compare them with a fresh build
"""
import re
import struct
import sys
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'release_standalone/ShatteredDawn/gfx/fonts'
OUT = ROOT / 'mod/gfx/fonts'
FACE = ROOT / 'tools/fonts/LiberationSans-Regular.ttf'
SS = 8          # drawn eight times larger, then averaged
SHEET = 512
LETTERS = [chr(c) for c in range(0xC0, 0x250) if chr(c).isalpha()]
BESIDE = 'ďľĽť'   # the mark stands beside the letter and needs its own room
MARKS = list('¡¿«»°·–—‘’“”„•…')
# name: (font with the plain letters, size of the face with the same cap height)
FONTS = {'DHGE_latin_ext_16': ('kkklx_16', 17.4), 'DHGE_latin_ext_18': ('kkklx_18', 24.6)}


def read_plain(name):
    head, glyphs = {}, {}
    sheet = np.asarray(Image.open(SOURCE / f'{name}.dds').convert('RGBA'))[..., 3]
    for line in (SOURCE / f'{name}.fnt').read_text(encoding='utf-8', errors='replace').splitlines():
        d = {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', line)}
        if line.startswith('common'):
            head = d
        elif line.startswith('char id'):
            d['alpha'] = sheet[d['y']:d['y'] + d['height'], d['x']:d['x'] + d['width']].astype(float)
            glyphs[chr(d['id'])] = d
    return head, glyphs


def draw(ch, font, base, pad):
    """Alpha of a glyph on a cell whose baseline is `base` + pad rows from the top, and its advance."""
    advance = font.getlength(ch) / SS
    w = int(advance) + 2 * pad + 3
    im = Image.new('L', (w * SS, (base + 3 * pad) * SS))
    ImageDraw.Draw(im).text((pad * SS, (base + pad) * SS), ch, 255, font=font, anchor='ls')
    return np.asarray(im, float).reshape(base + 3 * pad, SS, w, SS).mean((1, 3)), advance


def build(name):
    source, size = FONTS[name]
    head, plain = read_plain(source)
    # The letters stand lower than the font file says, so the baseline is measured on an n.
    base, pad = plain['n']['yoffset'] + int(np.nonzero(plain['n']['alpha'].sum(1) > 255)[0][-1]) + 1, 6
    font = ImageFont.truetype(str(FACE), size * SS)
    no_glyph = bytes(font.getmask('\uFFFE'))
    sheet, lines = np.zeros((SHEET, SHEET), np.uint8), []
    x = y = 1
    tallest = 0
    for ch in LETTERS + MARKS:
        if bytes(font.getmask(ch)) == no_glyph:
            continue
        cell, advance = draw(ch, font, base, pad)
        letter, shift = unicodedata.normalize('NFD', ch)[0], 0
        if letter != ch and letter in plain and ch not in BESIDE:
            # the same width as the plain letter of kkklx, and in the same place between its neighbours
            old, new = plain[letter], np.nonzero(draw(letter, font, base, pad)[0].sum(0) > 60)[0]
            ink = np.nonzero(old['alpha'].sum(0) > 60)[0] + old['xoffset'] + pad
            advance, shift = old['xadvance'], round((ink[0] + ink[-1] - new[0] - new[-1]) / 2)
        ink = np.nonzero(cell > 8)
        t, b, l, r = ink[0].min(), ink[0].max() + 1, ink[1].min(), ink[1].max() + 1
        h, w = b - t, r - l
        if x + w + 1 > SHEET:
            x, y, tallest = 1, y + tallest + 1, 0
        if y + h + 1 > SHEET:
            raise SystemExit(f'{name}: the sheet is full')
        sheet[y:y + h, x:x + w] = np.clip(np.rint(cell[t:b, l:r]), 0, 255)
        lines.append(f'char id={ord(ch)} x={x} y={y} width={w} height={h} xoffset={l - pad + shift} yoffset={t - pad} '
                     f'xadvance={round(advance)} page=0 chnl=15')
        x, tallest = x + w + 1, max(tallest, h)
    fnt = '\n'.join([f'info face="DHGE latin" size={head["lineHeight"]} bold=0 italic=0 charset="" unicode=1 stretchH=100 '
                     'smooth=1 aa=1 padding=0,0,0,0 spacing=1,1 outline=0',
                     f'common lineHeight={head["lineHeight"]} base={head["base"]} scaleW={SHEET} scaleH={SHEET} pages=1 packed=0 '
                     'alphaChnl=0 redChnl=3 greenChnl=3 blueChnl=3',
                     f'page id=0 file="{name}.dds"', f'chars count={len(lines)}', *lines, '']).encode('ascii')
    pixels = np.zeros((SHEET, SHEET, 4), np.uint8)   # black ink, as in kkklx: the windows do not colour this font
    pixels[..., 3] = sheet
    dds = struct.pack('<4s7I44x8I5I', b'DDS ', 124, 0x100F, SHEET, SHEET, SHEET * 4, 0, 0,
                      32, 0x41, 0, 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000, 0x1000, 0, 0, 0, 0) + pixels.tobytes()
    return {f'{name}.fnt': fnt, f'{name}.dds': dds}


def main():
    files = {k: v for name in FONTS for k, v in build(name).items()}
    if '--check' in sys.argv[1:]:
        # git may have checked the .fnt out with Windows line ends
        on_disk = lambda n: (OUT / n).read_bytes().replace(b'\r\n', b'\n') if n.endswith('.fnt') else (OUT / n).read_bytes()
        stale = [n for n, data in files.items() if not (OUT / n).is_file() or on_disk(n) != data]
        print('STALE ' + ', '.join(stale) if stale else f'OK {len(files)} files')
        return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for n, data in files.items():
        (OUT / n).write_bytes(data)
        print(n, len(data))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
