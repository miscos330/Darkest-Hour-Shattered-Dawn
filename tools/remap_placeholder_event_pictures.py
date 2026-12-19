"""Replace the GFX_report_AUS_Anschluss_Vote placeholder picture in hand-maintained event files (v6.3.0).

The table is tools/data/event_picture_map.json: event id -> existing report picture, with the reason it fits.
Only its "hand_maintained" section is applied here. The "by_theme" section (Act III, 1980 endings, focus
graduation, super events #121-#144) and "generator_owned" (DHGE_rt_events.txt) belong to generator scripts,
which read the same table, so this script never writes those files.

    python -X utf8 tools/remap_placeholder_event_pictures.py           # apply the table
    python -X utf8 tools/remap_placeholder_event_pictures.py --check   # exit 1 if a file or the table is off
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _paths import DEFAULT_GAME_DIR, STANDALONE_DIR  # noqa: E402

MOD_DIR = PROJECT_ROOT / "mod"
MAP_PATH = SCRIPT_DIR / "data" / "event_picture_map.json"
PLACEHOLDER = "GFX_report_AUS_Anschluss_Vote"

SPRITE_BLOCK_RE = re.compile(r"(?:spriteType|frameAnimatedSpriteType)\s*=\s*\{([^{}]*)\}", re.I)
SPRITE_NAME_RE = re.compile(r'\bname\s*=\s*"([^"]+)"')
SPRITE_TEXTURE_RE = re.compile(r'\btexturefile\s*=\s*"([^"]+)"', re.I)
EVENT_ID_RE = re.compile(r"^\s*id\s*=\s*([\w.\-]+)", re.M)
PICTURE_RE = re.compile(r"^(\s*picture\s*=\s*)(\S+)", re.M)


def load_map(path: Path = MAP_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def iter_map_pictures(table: dict):
    """Yield (section, key, picture) for every picture the table names, applied here or not."""
    for rel, events in table["hand_maintained"].items():
        for eid, entry in events.items():
            yield f"hand_maintained:{rel}", eid, entry["picture"]
    for rel, owned in table.get("generator_owned", {}).items():
        for eid, entry in owned["events"].items():
            yield f"generator_owned:{rel}", eid, entry["picture"]
    for theme, block in table.get("by_theme", {}).items():
        for eid, entry in block.get("events", {}).items():
            yield f"by_theme:{theme}", eid, entry["picture"]
    for theme, entry in table.get("themes", {}).items():
        yield "themes", theme, entry["picture"]


def _gfx_files(root: Path) -> dict[str, Path]:
    base = root / "interface"
    if not base.is_dir():
        return {}
    return {fp.relative_to(root).as_posix().lower(): fp for fp in sorted(base.rglob("*.gfx"))}


def index_sprites(game_dir: Path | None = DEFAULT_GAME_DIR, mod_dir: Path = MOD_DIR) -> dict[str, str]:
    """Sprite name -> texture path, for the mod's interface and the vanilla interface files it does not replace.

    The mod's descriptor has no replace_path for interface/, but a mod file with the same relative path as a
    vanilla file replaces that whole file, so those vanilla files are skipped.
    """
    mod_files = _gfx_files(mod_dir)
    files = list(mod_files.values())
    if game_dir is not None:
        files += [fp for rel, fp in _gfx_files(game_dir).items() if rel not in mod_files]
    sprites: dict[str, str] = {}
    for fp in files:
        raw = fp.read_text(encoding="utf-8", errors="replace")
        for block in SPRITE_BLOCK_RE.finditer(raw):
            name = SPRITE_NAME_RE.search(block.group(1))
            tex = SPRITE_TEXTURE_RE.search(block.group(1))
            if name:
                sprites.setdefault(name.group(1), tex.group(1) if tex else "")
    return sprites


def texture_exists(texture: str, roots: list[Path]) -> bool:
    rel = texture.replace("\\", "/")
    return any((root / rel).is_file() for root in roots)


def split_events(text: str) -> list[tuple[int, int, str | None]]:
    """(start, end, id) for every top-level `name = { ... }` block; comments and strings are skipped."""
    blocks: list[tuple[int, int, str | None]] = []
    depth, start, i, n = 0, -1, 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            nl = text.find("\n", i)
            i = n if nl < 0 else nl
            continue
        if c == '"':
            close = text.find('"', i + 1)
            i = n if close < 0 else close + 1
            continue
        if c == "{":
            if depth == 0:
                start = text.rfind("\n", 0, i) + 1
            depth += 1
        elif c == "}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"unbalanced '}}' at offset {i}")
            if depth == 0:
                body = re.sub(r"#[^\n]*", "", text[start:i + 1])
                m = EVENT_ID_RE.search(body)
                blocks.append((start, i + 1, m.group(1) if m else None))
        i += 1
    if depth != 0:
        raise ValueError("unbalanced '{' at end of file")
    return blocks


def remap_text(text: str, mapping: dict[str, dict], rel: str) -> tuple[str, list[str]]:
    """Return the new text and the problems found. Only placeholder pictures of mapped events change."""
    problems: list[str] = []
    out: list[str] = []
    pos = 0
    seen: set[str] = set()
    for start, end, eid in split_events(text):
        block = text[start:end]
        if eid in mapping:
            seen.add(eid)
            want = mapping[eid]["picture"]
            pictures = PICTURE_RE.findall(block)
            if len(pictures) != 1:
                problems.append(f"{rel}: {eid} has {len(pictures)} picture lines, expected 1")
            elif pictures[0][1] == PLACEHOLDER:
                block = PICTURE_RE.sub(lambda m: m.group(1) + want, block, count=1)
            elif pictures[0][1] != want:
                problems.append(f"{rel}: {eid} picture is {pictures[0][1]}, the table says {want}")
        elif PLACEHOLDER in re.sub(r"#[^\n]*", "", block):
            problems.append(f"{rel}: {eid or 'block at offset ' + str(start)} uses {PLACEHOLDER} but is not in the table")
        out.append(text[pos:start])
        out.append(block)
        pos = end
    out.append(text[pos:])
    for eid in sorted(set(mapping) - seen):
        problems.append(f"{rel}: table event {eid} not found in the file")
    return "".join(out), problems


def read_event_file(path: Path) -> tuple[bytes, str]:
    raw = path.read_bytes()
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    return bom, raw[len(bom):].decode("utf-8")


def validate_table(table: dict, sprites: dict[str, str], have_vanilla: bool, texture_roots: list[Path]) -> list[str]:
    problems: list[str] = []
    if table.get("placeholder") != PLACEHOLDER:
        problems.append(f"table placeholder is {table.get('placeholder')!r}, expected {PLACEHOLDER}")
    for section, key, pic in iter_map_pictures(table):
        if pic == PLACEHOLDER:
            problems.append(f"{section}: {key} maps to the placeholder itself")
        elif pic not in sprites:
            # Without a game install only mod sprites are indexed; vanilla names cannot be judged there.
            if have_vanilla or not pic.startswith("GFX_report_event_"):
                problems.append(f"{section}: {key} -> {pic} is not a registered sprite")
        elif texture_roots and sprites[pic] and not texture_exists(sprites[pic], texture_roots):
            problems.append(f"{section}: {key} -> {pic} texture {sprites[pic]} not found")
    for rel, events in table["hand_maintained"].items():
        for eid, entry in events.items():
            if not entry.get("reason"):
                problems.append(f"hand_maintained:{rel}: {eid} has no reason")
    return problems


def run(check: bool, table_path: Path = MAP_PATH, mod_dir: Path = MOD_DIR,
        game_dir: Path | None = DEFAULT_GAME_DIR) -> int:
    table = load_map(table_path)
    have_vanilla = game_dir is not None and (game_dir / "interface").is_dir()
    sprites = index_sprites(game_dir if have_vanilla else None, mod_dir)
    texture_roots = [mod_dir, STANDALONE_DIR, game_dir] if have_vanilla and STANDALONE_DIR.is_dir() else []
    problems = validate_table(table, sprites, have_vanilla, texture_roots)

    changed: list[tuple[Path, bytes]] = []
    replaced = 0
    for rel, mapping in table["hand_maintained"].items():
        path = mod_dir / rel
        if not path.is_file():
            problems.append(f"{rel}: file missing")
            continue
        bom, text = read_event_file(path)
        new_text, file_problems = remap_text(text, mapping, rel)
        problems += file_problems
        if new_text != text:
            replaced += text.count(PLACEHOLDER) - new_text.count(PLACEHOLDER)
            changed.append((path, bom + new_text.encode("utf-8")))

    if not have_vanilla:
        print("note: no game install found, vanilla sprite names were not checked")
    if check:
        for path, _ in changed:
            problems.append(f"{path.relative_to(mod_dir).as_posix()}: still has placeholder pictures (run without --check)")
    for p in problems:
        print(f"ERROR: {p}")
    if problems:
        return 1
    if check:
        total = sum(len(m) for m in table["hand_maintained"].values())
        print(f"OK: {len(table['hand_maintained'])} files, {total} mapped events, no placeholder left")
        return 0
    for path, data in changed:
        path.write_bytes(data)
    print(f"replaced {replaced} placeholder pictures in {len(changed)} files")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 if a file or the table is off")
    ap.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    args = ap.parse_args(argv)
    return run(args.check, game_dir=args.game_dir)


if __name__ == "__main__":
    raise SystemExit(main())
