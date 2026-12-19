"""v6.6.0 phase-1 GUI fit checks (plan items 1.7, 1.11 text boxes, top-bar overlap).

Text width uses the real glyph advances from the .fnt files that core_chinese.gfx maps to each
font for l_simp_chinese (hoi_16mbs -> hoi_16mbs, hoi_16mbs_cryllic, Arial_14s), and the font's own
.fnt for English. Line height is max(lineHeight, CJK advance + 4), which gives 18 px for hoi_16mbs:
that is the value that reproduced the 1950 subtitle overflow seen in game.

Run: python -X utf8 -m unittest tools/test_v660_gui_fit.py
"""

from __future__ import annotations

import functools
import re
import sys
import unicodedata
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _paths import resolve_hoi4_game_dir  # noqa: E402
from _paths import skip_unless_assets  # noqa: E402
from pdx_parser import children_of, parse_file, strip_quotes  # noqa: E402

REPO = SCRIPT_DIR.parent
MOD = REPO / "mod"
BASE = REPO / "release_standalone" / "ShatteredDawn"
VANILLA = resolve_hoi4_game_dir()
# Vanilla only supplies the Latin hoi_*.fnt files; without it the Arial fallback is used.
ROOTS = (MOD, BASE, VANILLA)
LANGS = ("simp_chinese", "english")

FLAG_CH = ""  # [TAG.GetFlag] texticon
ICON_CH = ""  # £icon£ texticon
SPECIAL_W = {FLAG_CH: 24, ICON_CH: 24}


# ---------------------------------------------------------------- fonts
@functools.lru_cache(None)
def _listing(d: Path) -> dict[str, str]:
    try:
        return {c.name.casefold(): c.name for c in d.iterdir()}
    except OSError:
        return {}


def _find(rel: str) -> Path | None:
    # The engine resolves paths case-insensitively (mod/interface/_Topbar.gui is "interface/_topbar.gui" to it);
    # match that on a case-sensitive file system (Linux CI), root by root so MOD still overrides BASE and VANILLA.
    for root in ROOTS:
        p = root / rel
        if p.is_file():
            return p
        p = root
        for part in Path(rel).parts:
            name = _listing(p).get(part.casefold())
            if name is None:
                break
            p = p / name
        else:
            if p.is_file():
                return p
    return None


@functools.lru_cache(None)
def _fontmap() -> dict[str, list[str]]:
    p = _find("interface/core_chinese.gfx")
    out: dict[str, list[str]] = {}
    if p is None:
        return out
    for n in parse_file(p):
        if not isinstance(n.value, list):
            continue
        for c in children_of(n):
            if c.key != "bitmapfont_override" or not isinstance(c.value, list):
                continue
            name = None
            files: list[str] = []
            for k in children_of(c):
                if k.key == "name":
                    name = strip_quotes(k.value)
                elif k.key == "fontfiles" and isinstance(k.value, list):
                    files = [Path(strip_quotes(x.key)).name for x in k.value if x.key]
            if name:
                out[name] = files
    return out


@functools.lru_cache(None)
def _fnt(name: str) -> dict | None:
    p = _find(f"gfx/fonts/{name}.fnt")
    if p is None:
        return None
    adv: dict[int, int] = {}
    lh = 0
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("common"):
            m = re.search(r"lineHeight=(\d+)", line)
            lh = int(m.group(1)) if m else 0
        elif line.startswith("char "):
            m = re.search(r"id=(\d+).*?xadvance=(-?\d+)", line)
            if m:
                adv[int(m.group(1))] = int(m.group(2))
    return {"adv": adv, "lh": lh}


@functools.lru_cache(None)
def font_metrics(font: str, lang: str) -> dict:
    zh = _fontmap().get(font, [font])
    files = zh if lang == "simp_chinese" else [font] + zh
    fnts = [f for f in (_fnt(x) for x in files) if f]
    if not fnts:
        raise AssertionError(f"no .fnt found for {font} ({lang})")
    cjk = None
    for f in fnts:
        if 0x4E2D in f["adv"]:
            cjk = f["adv"][0x4E2D]
    if cjk is None:
        cjk = int(re.search(r"(\d+)", font).group(1)) - 2
    return {"fnts": fnts, "cjk": cjk, "lh": max(max(f["lh"] for f in fnts), cjk + 4)}


def line_height(font: str) -> int:
    return max(font_metrics(font, lang)["lh"] for lang in LANGS)


def char_w(font: str, lang: str, ch: str) -> float:
    if ch in SPECIAL_W:
        return SPECIAL_W[ch]
    fm = font_metrics(font, lang)
    o = ord(ch)
    for f in fm["fnts"]:
        if o in f["adv"]:
            return f["adv"][o]
    if lang != "simp_chinese":
        # English glyph sets lack CJK; the zh font set is what renders it.
        return char_w(font, "simp_chinese", ch)
    return fm["cjk"] if unicodedata.east_asian_width(ch) in ("W", "F") else fm["cjk"] / 2


def _is_cjk(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in ("W", "F") or ch in SPECIAL_W


def layout(text: str, font: str, lang: str, max_w: float) -> list[float]:
    """Greedy wrap: CJK breaks anywhere, Latin at spaces. Returns the width of each line."""
    lines: list[float] = []
    for para in text.split("\n"):
        tokens = re.findall(r"[^\S\n]+|[^\s]", para)
        words: list[str] = []
        for t in tokens:
            if words and not t.isspace() and not _is_cjk(t) and not words[-1].isspace() and not _is_cjk(words[-1][-1]):
                words[-1] += t
            else:
                words.append(t)
        w = 0.0
        gap = 0.0  # pending space: dropped at a line break, counted only before the next word
        for word in words:
            ww = sum(char_w(font, lang, c) for c in word)
            if word.isspace():
                gap += ww
                continue
            if w > 0 and w + gap + ww > max_w:
                lines.append(w)
                w = 0.0
            elif w > 0:
                w += gap
            gap = 0.0
            if ww > max_w:
                for c in word:
                    cw = char_w(font, lang, c)
                    if w + cw > max_w and w > 0:
                        lines.append(w)
                        w = 0.0
                    w += cw
            else:
                w += ww
        lines.append(w)
    return lines


# ---------------------------------------------------------------- localisation
_LOC_RX = re.compile(r'^\s+([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')


@functools.lru_cache(None)
def load_loc(lang: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for root in (BASE, MOD):
        d = root / "localisation" / lang
        if not d.is_dir():
            continue
        files = sorted(d.rglob("*.yml"), key=lambda p: ("replace" in p.parts, str(p)))
        for p in files:
            for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                m = _LOC_RX.match(line)
                if m:
                    out[m.group(1)] = m.group(2)
    return out


@functools.lru_cache(None)
def defined_texts() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    seen: dict[str, Path] = {}
    for root in (BASE, MOD):
        d = root / "common" / "scripted_localisation"
        if d.is_dir():
            for p in d.glob("*.txt"):
                seen[p.name.lower()] = p
    for p in seen.values():
        for n in parse_file(p):
            if n.key != "defined_text" or not isinstance(n.value, list):
                continue
            name = None
            keys: list[str] = []
            for c in children_of(n):
                if c.key == "name":
                    name = strip_quotes(c.value)
                elif c.key == "text" and isinstance(c.value, list):
                    for k in children_of(c):
                        if k.key == "localization_key":
                            keys.append(strip_quotes(k.value))
            if name:
                out.setdefault(name, []).extend(keys)
    return out


_SCOPED = re.compile(r"\[(?:(?:This|THIS|Root|ROOT|From|FROM|Prev|PREV)\.)?([A-Za-z0-9_]+)\]")


def expand(text: str, lang: str, samples: dict[str, str] | None = None, depth: int = 0) -> list[str]:
    """All render candidates of a loc key or literal, with dynamic values replaced by samples."""
    loc = load_loc(lang)
    dt = defined_texts()
    samples = samples or {}
    if depth > 6:
        return [text]
    if depth == 0 and text in loc:
        text = loc[text]
    m = _SCOPED.search(text)
    while m and m.group(1) not in dt:
        m = _SCOPED.search(text, m.end())
    if m:
        out: list[str] = []
        for key in dict.fromkeys(dt[m.group(1)]):
            if key in loc:
                for sub in expand(loc[key], lang, samples, depth + 1):
                    out.extend(expand(text[: m.start()] + sub + text[m.end():], lang, samples, depth + 1))
        return list(dict.fromkeys(out)) or [text]
    text = re.sub(r"\$([A-Za-z0-9_.\-]+)(?:\|[^$]*)?\$", lambda mm: loc.get(mm.group(1), ""), text)

    def dyn(mm: re.Match) -> str:
        body = mm.group(1)
        for pat, val in samples.items():
            if re.search(pat, body):
                return val
        if body.endswith(".GetFlag"):
            return FLAG_CH
        if body.startswith("?"):
            return "88"
        return "XXXX"

    text = re.sub(r"\[([^\]]*)\]", dyn, text)
    text = re.sub(r"£[A-Za-z0-9_\-|]+£?", ICON_CH, text)
    text = re.sub(r"§.", "", text)
    text = text.replace('\\"', '"').replace("\\n", "\n")
    return [text]


# ---------------------------------------------------------------- GUI
def _kv(node) -> dict:
    d: dict = {}
    for c in children_of(node):
        if not c.key:
            continue
        k = c.key.lower()
        if isinstance(c.value, list):
            d.setdefault(k, {x.key.lower(): strip_quotes(x.value) for x in c.value if x.key and isinstance(x.value, str)})
        else:
            d.setdefault(k, strip_quotes(c.value))
    return d


@functools.lru_cache(None)
def gui_index(rel: str) -> dict[str, dict]:
    """name -> {type, kv, parent chain}. Names must be unique inside one .gui file for the checked elements."""
    p = MOD / rel
    out: dict[str, dict] = {}

    def walk(nodes, chain):
        for n in nodes:
            if not (n.key and isinstance(n.value, list)):
                continue
            d = _kv(n)
            name = d.get("name")
            if name and n.key.lower().endswith("type"):
                out.setdefault(name, {"type": n.key.lower(), "kv": d, "chain": chain, "line": n.line})
                walk(n.value, chain + [name])
            else:
                walk(n.value, chain)

    walk(parse_file(p), [])
    return out


def elem(rel: str, name: str) -> dict:
    idx = gui_index(rel)
    if name not in idx:
        raise AssertionError(f"{rel}: element {name} not found")
    return idx[name]


def num(v, default=0.0) -> float:
    try:
        return float(str(v).strip().strip('"'))
    except (TypeError, ValueError):
        return default


def box(rel: str, name: str) -> tuple[float, float, float, float, dict]:
    d = elem(rel, name)["kv"]
    pos = d.get("position", {}) or {}
    if d.get("maxwidth") is not None:
        w, h = num(d.get("maxwidth")), num(d.get("maxheight"))
    else:
        sz = d.get("size", {}) or {}
        w, h = num(sz.get("width", sz.get("x"))), num(sz.get("height", sz.get("y")))
    return num(pos.get("x")), num(pos.get("y")), w, h, d


def fit_report(rel: str, name: str, samples: dict[str, str] | None = None, text: str | None = None) -> list[str]:
    """Return a list of failures: candidate strings that need more room than the box gives."""
    _, _, w, h, d = box(rel, name)
    font = d.get("font", "hoi_16mbs")
    lh = line_height(font)
    src = text or d.get("text") or ""
    max_lines = max(1, int((h + 1) // lh))
    bad: list[str] = []
    for lang in LANGS:
        for cand in expand(src, lang, samples):
            if not cand.strip():
                continue
            lines = layout(cand, font, lang, w)
            if len(lines) > max_lines:
                bad.append(f"{lang}: {len(lines)} lines x {lh}px > {name} {int(w)}x{int(h)} ({max_lines} line(s)): {cand[:70]!r}")
    return bad


# ---------------------------------------------------------------- sprite sizes and rectangles
_SPRITE_BLOCK = re.compile(r"\{([^{}]*)\}")


def _image_size(p: Path) -> tuple[int, int] | None:
    with open(p, "rb") as f:
        head = f.read(24)
    if head[:4] == b"DDS ":
        h, w = int.from_bytes(head[12:16], "little"), int.from_bytes(head[16:20], "little")
        return w, h
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    if p.suffix.lower() == ".tga":
        return int.from_bytes(head[12:14], "little"), int.from_bytes(head[14:16], "little")
    return None


@functools.lru_cache(None)
def sprite_index() -> dict[str, tuple[str, int]]:
    """sprite name (lower case) -> (texture path, frames); mod beats base beats vanilla."""
    out: dict[str, tuple[str, int]] = {}
    for root in (VANILLA, BASE, MOD):
        d = root / "interface"
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.gfx")):
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            for m in _SPRITE_BLOCK.finditer(txt):
                body = m.group(1)
                nm = re.search(r'\bname\s*=\s*"?([^"\s}]+)', body)
                tex = re.search(r'\btexturefile1?\s*=\s*"([^"]+)"', body, re.I)
                if nm and tex:
                    fr = re.search(r"\bnoOfFrames\s*=\s*(\d+)", body, re.I)
                    out[nm.group(1).lower()] = (tex.group(1), int(fr.group(1)) if fr else 1)
    return out


@functools.lru_cache(None)
def sprite_size(name: str) -> tuple[float, float] | None:
    ent = sprite_index().get(name.lower())
    if not ent:
        return None
    rel = re.sub(r"[\\/]+", "/", ent[0])
    # The engine falls back to the .dds when a .tga/.png named in the .gfx is missing.
    p = _find(rel) or _find(str(Path(rel).with_suffix(".dds")).replace("\\", "/"))
    s = _image_size(p) if p else None
    if not s:
        return None
    return s[0] / max(ent[1], 1), float(s[1])


def _dim(v, ref: float) -> float | None:
    s = str(v).strip().strip('"')
    if s.endswith("%%") or s.endswith("%"):
        try:
            return ref * float(s.rstrip("%")) / 100
        except ValueError:
            return None
    try:
        return float(s)
    except ValueError:
        return None


def _rect(node, pw: float, ph: float, use_show: bool = False) -> tuple[float, float, float | None, float | None, dict]:
    d = _kv(node)
    t = node.key.lower()
    pos = (d.get("show_position") if use_show and d.get("show_position") else d.get("position")) or {}
    x, y = num(pos.get("x")), num(pos.get("y"))
    w = h = None
    if t in ("instanttextboxtype", "textboxtype"):
        w, h = num(d.get("maxwidth")), num(d.get("maxheight"))
    elif d.get("size"):
        sz = d["size"]
        w, h = _dim(sz.get("width", sz.get("x", 0)), pw), _dim(sz.get("height", sz.get("y", 0)), ph)
    elif t in ("icontype", "buttontype", "checkboxtype"):
        sp = d.get("spritetype") or d.get("quadtexturesprite")
        s = sprite_size(sp) if isinstance(sp, str) else None
        if s:
            sc = num(d.get("scale", 1), 1.0)
            w, h = s[0] * sc, s[1] * sc
    if str(d.get("centerposition", "")).lower() == "yes" and w and h:
        x, y = x - w / 2, y - h / 2
    o = str(d.get("orientation", "upper_left")).lower()
    if "right" in o:
        x += pw
    elif o in ("center", "center_up", "center_down"):
        x += pw / 2
    if o.startswith("lower") or o == "center_down":
        y += ph
    elif o in ("center", "center_left", "center_right"):
        y += ph / 2
    return x, y, w, h, d


def subtree_rects(node, pw: float, ph: float, ax: float, ay: float, path: str, out: list, use_show: bool = False) -> None:
    for c in children_of(node):
        if not (c.key and isinstance(c.value, list) and c.key.lower().endswith("type")):
            continue
        x, y, w, h, d = _rect(c, pw, ph, use_show)
        name = d.get("name", "?")
        out.append((f"{path}/{name}", c.key.lower(), ax + x, ay + y, w, h))
        if c.key.lower() in ("containerwindowtype", "windowtype"):
            subtree_rects(c, w or 0, h or 0, ax + x, ay + y, f"{path}/{name}", out, use_show)


def top_windows(rel: str) -> dict[str, object]:
    p = _find(rel)
    out: dict[str, object] = {}
    if p is None:
        return out
    for top in parse_file(p):
        if top.key and top.key.lower() == "guitypes":
            for c in children_of(top):
                if c.key and isinstance(c.value, list):
                    nm = _kv(c).get("name")
                    if nm:
                        out[nm] = c
    return out


def overlap(a, b, slack: float = 0.0) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return min(ax + aw, bx + bw) - max(ax, bx) > slack and min(ay + ah, by + bh) - max(ay, by) > slack


def _sgui_windows(parent_token: str) -> dict[str, dict]:
    """window_name -> {'file', 'visible'} for every scripted GUI under parent_window_token."""
    out: dict[str, dict] = {}
    seen: dict[str, Path] = {}
    for root in (BASE, MOD):
        d = root / "common" / "scripted_guis"
        if d.is_dir():
            for p in d.glob("*.txt"):
                seen[p.name.lower()] = p
    for p in seen.values():
        txt = p.read_text(encoding="utf-8-sig", errors="replace")
        for n in parse_file(p):
            if n.key != "scripted_gui" or not isinstance(n.value, list):
                continue
            for sg in children_of(n):
                if not isinstance(sg.value, list):
                    continue
                d = {c.key: c for c in children_of(sg) if c.key}
                if "parent_window_token" in d and strip_quotes(d["parent_window_token"].value) == parent_token and "window_name" in d:
                    vis = ""
                    if "visible" in d:
                        lines = txt.splitlines()
                        start = d["visible"].line - 1
                        depth = 0
                        for ln in lines[start:]:
                            vis += ln + "\n"
                            depth += ln.count("{") - ln.count("}")
                            if depth <= 0:
                                break
                    out[strip_quotes(d["window_name"].value)] = {"file": p.name, "visible": vis}
    return out


# ---------------------------------------------------------------- top bar scene
TOPBAR_WIDTHS = ((1600, 900), (1920, 1080), (2560, 1440))
COMPACT_ONLY = "check_variable = { DHGE_tb_compact = 1 }"
CLASSIC_ONLY = "NOT = { check_variable = { DHGE_tb_compact = 1 } }"
HIDDEN_WHEN_DRAWER_OPEN = "NOT = { check_variable = { DHGE_tb_drawer_open = 1 } }"


@functools.lru_cache(None)
def _gui_files() -> tuple[str, ...]:
    names: dict[str, str] = {}
    for root in (BASE, MOD):
        d = root / "interface"
        if d.is_dir():
            for p in d.glob("*.gui"):
                names[p.name.lower()] = f"interface/{p.name}"
    return tuple(sorted(names.values()))


def _window_node(wname: str, prefix: str = ""):
    for rel in _gui_files():
        if prefix and not rel.lower().startswith(prefix):
            continue
        node = top_windows(rel).get(wname)
        if node is not None:
            return node
    return None


def topbar_obstacles(W: int, H: int) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Vanilla/DH controls in the top_bar frame (origin = the topbar window), DH extension in its open state."""
    rects: list = []
    tb = top_windows("interface/topbar.gui")["topbar"]
    subtree_rects(tb, W, H, 0, 0, "topbar", rects)
    anchor = next(r for r in rects if r[0].endswith("/dh_topbar_extension_window_anchor"))
    dh = top_windows("interface/_Topbar.gui")
    panel = dh["dh_topbar_extension_panel_window"]
    px, py, pw, ph, _ = _rect(panel, W, H)
    ox, oy = anchor[2] + px, anchor[3] + py
    rects.append(("dh_topbar_extension_panel_window", "containerwindowtype", ox, oy, pw, ph))
    subtree_rects(panel, pw, ph, ox, oy, "dh_topbar_extension_panel_window", rects)
    subtree_rects(dh["dh_topbar_extension_window"], pw, ph, ox, oy, "dh_topbar_extension_window", rects, use_show=True)
    for wname in sorted(_sgui_windows("top_bar")):
        if wname.startswith("DHGE_"):
            continue
        node = _window_node(wname)
        if node is None:
            continue
        x, y, w, h, _ = _rect(node, W, H)
        rects.append((wname, "containerwindowtype", x, y, w, h))
        subtree_rects(node, w or 0, h or 0, x, y, wname, rects)
    out = [("alerts.gui/alert_icon_row", alert_row(W))]
    for path, typ, x, y, w, h in rects:
        if not w or not h or typ == "gridboxtype":
            continue  # unknown size, or a dynamic list (alerts)
        if typ == "icontype" and path.endswith("/background") and w > 1000:
            continue  # the bar artwork itself, not a control
        if typ in ("containerwindowtype", "windowtype") and (w >= 0.5 * W or path.endswith("_anchor")):
            continue  # grouping frames; their children are listed
        out.append((path, (x, y, w, h)))
    return out


def alert_row(W: int) -> tuple[float, float, float, float]:
    """First row of engine alert icons (interface/alerts.gui), in the top_bar frame.

    Icons start at alerticon_startposition and step alerticon_offset.x to the right until
    width - alerticon_endposition.x (a v6.1.0 2560x1440 capture showed nine icons on one row,
    past start + endposition, so the break is measured from the right edge).
    """
    pos: dict[str, tuple[float, float]] = {}
    icon_h = 38.0
    p = _find("interface/alerts.gui")
    for top in parse_file(p):
        if not (top.key and top.key.lower() == "guitypes"):
            continue
        for c in children_of(top):
            kv = _kv(c)
            if c.key and c.key.lower() == "positiontype":
                pv = next((ch for ch in children_of(c) if ch.key == "position"), None)
                if pv is not None:
                    xy = _kv(pv)
                    pos[kv.get("name")] = (num(xy.get("x")), num(xy.get("y")))
            elif kv.get("name") == "global_alerticon_window":
                sz = next((ch for ch in children_of(c) if ch.key == "size"), None)
                if sz is not None:
                    icon_h = num(_kv(sz).get("height"), icon_h)
    sx, sy = pos["alerticon_startposition"]
    ex = pos["alerticon_endposition"][0]
    return (sx, sy, W - ex - sx, icon_h)


def dhge_topbar_windows(W: int, H: int) -> list[dict]:
    out = []
    for wname, meta in sorted(_sgui_windows("top_bar").items()):
        if not wname.startswith("DHGE_"):
            continue
        node = _window_node(wname, "interface/dhge_")
        if node is None:
            raise AssertionError(f"no .gui window for top_bar scripted GUI {wname}")
        x, y, w, h, _ = _rect(node, W, H)
        vis = meta["visible"]
        mode = "classic" if CLASSIC_ONLY in vis else ("compact" if COMPACT_ONLY in vis else "both")
        out.append({"name": wname, "rect": (x, y, w, h), "mode": mode, "vis": vis})
    return out


# ================================================================= tests
class StartupWizardFit(unittest.TestCase):
    REL = "interface/DHGE_startup_ui.gui"
    # Interior rows of the three wells painted in DHGE_startup_panel_bg.png (720x580).
    TOP_WELL = (61, 125)
    MID_WELL = (139, 361)
    LOW_WELL = (375, 497)

    def test_background_art_is_the_measured_one(self) -> None:
        p = MOD / "gfx/interface/DHGE_redux/DHGE_startup_panel_bg.png"
        self.assertEqual(_image_size(p), (720, 580), "re-measure the well rows if the panel art changes")

    # Measuring needs the .fnt files: hoi_* from the game install, the Arial CJK fallbacks from release_standalone.
    @skip_unless_assets(game=True, standalone=True)
    def test_every_subtitle_fits_its_box(self) -> None:
        self.assertEqual(fit_report(self.REL, "DHGE_sw_subtitle"), [])
        _, _, _, h, _d = box(self.REL, "DHGE_sw_subtitle")
        self.assertGreaterEqual(h, 3 * line_height("hoi_16mbs"), "room for three lines")

    def test_subtitle_clips_and_covers_every_start(self) -> None:
        _, _, _, _h, d = box(self.REL, "DHGE_sw_subtitle")
        self.assertEqual(d.get("fixedsize"), "yes", "a longer string must clip, not push into the badge row")
        keys = set(defined_texts()["DHGE_GetStartupSubtitle"])
        self.assertIn("DHGE_SW_ACT2_SUBTITLE_1950_NATIVE", keys)
        self.assertIn("DHGE_SW_ACT2_SUBTITLE_YALTA_NATIVE", keys)

    @skip_unless_assets(game=True, standalone=True)
    def test_one_line_rows_fit(self) -> None:
        for name in ("DHGE_sw_title", "DHGE_sw_nation_badge", "DHGE_sw_brief_header", "DHGE_sw_opts_header"):
            with self.subTest(name=name):
                self.assertEqual(fit_report(self.REL, name), [])

    def test_rows_stack_inside_the_wells(self) -> None:
        sub = box(self.REL, "DHGE_sw_subtitle")
        badge = box(self.REL, "DHGE_sw_nation_badge")
        head = box(self.REL, "DHGE_sw_brief_header")
        scroll = box(self.REL, "DHGE_sw_brief_scroll")
        opts = box(self.REL, "DHGE_sw_opts_header")
        self.assertGreaterEqual(sub[1], self.TOP_WELL[0])
        self.assertLessEqual(sub[1] + sub[3], self.TOP_WELL[1])
        for b in (badge, head, scroll):
            self.assertGreaterEqual(b[1], self.MID_WELL[0])
            self.assertLessEqual(b[1] + b[3], self.MID_WELL[1])
        self.assertLessEqual(badge[1] + badge[3], head[1])
        self.assertLessEqual(head[1] + head[3], scroll[1])
        self.assertGreaterEqual(opts[1], self.LOW_WELL[0])


@skip_unless_assets(game=True, standalone=True)
class DhgeTextBoxFit(unittest.TestCase):
    """The boxes the 2026-12-18 audit found too small for their longest string (plan 1.11)."""

    BOXES = (
        ("interface/DHGE_achievements.gui", "ach_desc", None),
        ("interface/DHGE_act2_coldwar_gui.gui", "DHGE_act2_cw_track_badge", None),
        ("interface/DHGE_act2_coldwar_gui.gui", "DHGE_act2_cw_title", None),
        ("interface/DHGE_act2_coldwar_gui.gui", "DHGE_cw_sp_rank_txt", None),
        ("interface/DHGE_act2_coldwar_gui.gui", "DHGE_cw_sp_proxy_txt", None),
        ("interface/DHGE_almanac.gui", "DHGE_alm_sort_lbl", None),
        ("interface/DHGE_auto_hub.gui", "DHGE_ov_auto_medal_note", None),
        ("interface/DHGE_auto_hub.gui", "DHGE_ar_slots_label", None),
        ("interface/DHGE_htd_presets.gui", "DHGE_htd_subtitle", None),
        ("interface/DHGE_htd_presets.gui", "DHGE_htd_entry_name", None),
        ("interface/DHGE_htd_presets.gui", "DHGE_htd_entry_meta", None),
        ("interface/DHGE_htd_presets.gui", "DHGE_htd_entry_status", None),
        ("interface/DHGE_proxy_theater.gui", "DHGE_px_sel_heat_bal", {r"heat": "100", r"bal": "+50"}),
        ("interface/DHGE_redux_ui.gui", "DHGE_dash_world_hint", None),
        ("interface/DHGE_theater_warroom.gui", "DHGE_twr_war_l1", None),
        ("interface/DHGE_v460_warlord_alignment.gui", "DHGE_wl_col_left", {r"DHGE_wl_": "100"}),
        ("interface/DHGE_v460_warlord_alignment.gui", "DHGE_wl_col_right", {r"DHGE_wl_": "100"}),
        ("interface/DHGE_v460_warlord_alignment.gui", "DHGE_wl_subtitle", None),
    )

    def test_longest_strings_fit(self) -> None:
        for rel, name, samples in self.BOXES:
            with self.subTest(box=name):
                self.assertEqual(fit_report(rel, name, samples), [])

    def test_measurement_catches_an_overflow(self) -> None:
        # Guards against a metric that silently measures everything as fitting.
        lines = layout("轨道 D：不可思议行动（盟军对阵共产国际）", "hoi_16mbs", "simp_chinese", 160)
        self.assertEqual(len(lines), 2)
        self.assertEqual(line_height("hoi_16mbs"), 18)
        self.assertEqual(char_w("hoi_16mbs", "simp_chinese", "中"), 14)


class DhgeLayoutGeometry(unittest.TestCase):
    def _no_overlap(self, rel: str, names: list[str]) -> None:
        rects = {n: _sized(rel, n) for n in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                with self.subTest(a=a, b=b):
                    self.assertFalse(overlap(rects[a], rects[b]), f"{a} {rects[a]} overlaps {b} {rects[b]}")

    def _inside(self, rel: str, parent: str, names: list[str]) -> None:
        _, _, pw, ph, _ = box(rel, parent)
        for n in names:
            x, y, w, h = _sized(rel, n)
            with self.subTest(child=n):
                self.assertTrue(x >= 0 and y >= 0 and x + w <= pw and y + h <= ph, f"{n} {(x, y, w, h)} outside {parent} {pw}x{ph}")

    @skip_unless_assets(game=True, standalone=True)  # sizes DHGE_htd_apply_btn from its sprite
    def test_htd_preset_row(self) -> None:
        rel = "interface/DHGE_htd_presets.gui"
        names = ["DHGE_htd_entry_name", "DHGE_htd_entry_meta", "DHGE_htd_entry_status", "DHGE_htd_apply_btn"]
        self._no_overlap(rel, names)
        self._inside(rel, "DHGE_htd_preset_entry", names)
        slot = elem(rel, "DHGE_htd_preset_grid")["kv"]["slotsize"]
        self.assertGreaterEqual(num(slot["height"]), box(rel, "DHGE_htd_preset_entry")[3])
        self._inside(rel, "DHGE_htd_toolbar", ["DHGE_htd_subtitle", "DHGE_htd_era_hint"])
        frames = ["DHGE_htd_header", "DHGE_htd_toolbar", "DHGE_htd_list_box", "DHGE_htd_footer"]
        self._no_overlap(rel, frames)
        self._inside(rel, "DHGE_htd_panel_window", frames)
        _, y, _, h, _ = box(rel, "DHGE_htd_panel_window")
        self.assertLessEqual(y + h, 768 - 40, "the drawer must still fit a 1366x768 screen")

    def test_warlord_matrix(self) -> None:
        rel = "interface/DHGE_v460_warlord_alignment.gui"
        buttons = [n for n, e in gui_index(rel).items() if e["type"] == "buttontype"]
        self._no_overlap(rel, ["DHGE_wl_slot_left", "DHGE_wl_slot_right", "DHGE_wl_subtitle"] + buttons)
        self._inside(rel, "DHGE_warlord_alignment_window", ["DHGE_wl_slot_left", "DHGE_wl_slot_right"] + buttons)
        self._inside(rel, "DHGE_wl_slot_left", ["DHGE_wl_col_left"])
        self._inside(rel, "DHGE_wl_slot_right", ["DHGE_wl_col_right"])

    @skip_unless_assets(game=True, standalone=True)  # sizes DHGE_act2_cw_refresh_btn from its sprite
    def test_coldwar_header_row(self) -> None:
        rel = "interface/DHGE_act2_coldwar_gui.gui"
        names = ["DHGE_act2_cw_title", "DHGE_act2_cw_defcon_ornament", "DHGE_act2_cw_track_badge", "DHGE_act2_cw_refresh_btn"]
        self._no_overlap(rel, names)
        self._inside(rel, "DHGE_act2_cw_header", names)

    def test_small_fixes_stay_in_their_parents(self) -> None:
        self._inside("interface/DHGE_achievements.gui", "DHGE_ach_entry", ["ach_name", "ach_desc"])
        self._no_overlap("interface/DHGE_achievements.gui", ["ach_name", "ach_desc"])
        self._inside("interface/DHGE_almanac.gui", "DHGE_almanac_window", ["DHGE_alm_sort_btn", "DHGE_alm_sort_lbl"])
        self._no_overlap("interface/DHGE_almanac.gui", ["DHGE_alm_tab_5_btn", "DHGE_alm_sort_btn"])
        self._inside("interface/DHGE_auto_hub.gui", "DHGE_auto_tab1_window", ["DHGE_ov_auto_medal_note"])
        self._inside("interface/DHGE_proxy_theater.gui", "DHGE_px_right_pane", ["DHGE_px_sel_heat_bal"])
        hint = _sized("interface/DHGE_redux_ui.gui", "DHGE_dash_world_hint")
        china = _sized("interface/DHGE_redux_ui.gui", "DHGE_dash_open_china_btn")
        self.assertLessEqual(hint[1] + hint[3], china[1])


def _sized(rel: str, name: str) -> tuple[float, float, float, float]:
    """Element box in its parent's frame, sprite-sized for icons/buttons without an explicit size."""
    e = elem(rel, name)
    p = MOD / rel
    for top in parse_file(p):
        stack = [top]
        while stack:
            n = stack.pop()
            if not (n.key and isinstance(n.value, list)):
                continue
            if n.line == e["line"] and _kv(n).get("name") == name:
                x, y, w, h, _ = _rect(n, 0, 0)
                if w is None or h is None:
                    raise AssertionError(f"{rel}: cannot size {name}")
                return x, y, w, h
            stack.extend(children_of(n))
    raise AssertionError(f"{rel}: {name} not found")


class TopBarEntriesDoNotOverlap(unittest.TestCase):
    """DHGE top-bar entries against the vanilla/DH top-bar controls at 1600, 1920 and 2560 widths."""

    def test_obstacle_scene_is_complete(self) -> None:
        paths = [p for p, _ in topbar_obstacles(1920, 1080)]
        self.assertIn("dh_topbar_extension_panel_window", paths)
        self.assertTrue(any(p.endswith("/nukes") for p in paths), "vanilla nukes counter missing")
        self.assertIn("alerts.gui/alert_icon_row", paths, "engine alert icons missing")
        x, y, w, h = alert_row(1920)
        self.assertEqual((x, y, h), (800, 50, 38), "re-measure the alert row if alerts.gui moves it")

    # GFX_armyoverview_buttons_bg is defined in the game's interface/topbar.gfx; without the game it has no size
    # and drops out of the scene, so only this part needs the install.
    @skip_unless_assets(game=True)
    def test_vanilla_sprite_obstacles_are_sized(self) -> None:
        paths = [p for p, _ in topbar_obstacles(1920, 1080)]
        self.assertTrue(any(p.endswith("/armyoverview_buttons_bg") for p in paths), "vanilla right-hand block missing")

    def test_entries_clear_vanilla_and_dh_controls(self) -> None:
        for W, H in TOPBAR_WIDTHS:
            obstacles = topbar_obstacles(W, H)
            for win in dhge_topbar_windows(W, H):
                for path, r in obstacles:
                    with self.subTest(width=W, window=win["name"], obstacle=path):
                        self.assertFalse(overlap(win["rect"], r), f"{win['rect']} vs {r}")

    def test_entries_do_not_overlap_each_other(self) -> None:
        for W, H in TOPBAR_WIDTHS:
            wins = dhge_topbar_windows(W, H)
            for mode in ("compact", "classic"):
                shown = [w for w in wins if w["mode"] in ("both", mode)]
                for i, a in enumerate(shown):
                    for b in shown[i + 1:]:
                        if "DHGE_tb_drawer_panel" in (a["name"], b["name"]) and (
                            HIDDEN_WHEN_DRAWER_OPEN in a["vis"] or HIDDEN_WHEN_DRAWER_OPEN in b["vis"]
                        ):
                            continue  # never shown together
                        with self.subTest(width=W, mode=mode, a=a["name"], b=b["name"]):
                            self.assertFalse(overlap(a["rect"], b["rect"]), f"{a['rect']} vs {b['rect']}")

    def test_entries_stay_on_screen(self) -> None:
        for W, H in TOPBAR_WIDTHS:
            for win in dhge_topbar_windows(W, H):
                x, y, w, h = win["rect"]
                with self.subTest(width=W, window=win["name"]):
                    self.assertTrue(x >= 0 and y >= 0 and x + w <= W and y + h <= H, win["rect"])


if __name__ == "__main__":
    unittest.main()
