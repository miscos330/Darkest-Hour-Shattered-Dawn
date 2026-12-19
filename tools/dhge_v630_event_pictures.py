"""Event picture and super-event sound lookups for the generators (v6.3.0 placeholder-picture fix, part B).

tools/data/event_picture_map.json is the one table of picks. remap_placeholder_event_pictures.py applies its
"hand_maintained" section; build_v600_finale.py and graduate_v600_all_focuses.py read its "by_theme" section
through this module, so the picks live in the table and nowhere else.

Lookups fail closed: a generator asking for an event the table does not cover, or a table section that names
events the generator does not write, raises instead of falling back to the old placeholder.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
MAP_PATH = TOOLS_DIR / "data" / "event_picture_map.json"
PLACEHOLDER = "GFX_report_AUS_Anschluss_Vote"


class PictureMapError(KeyError):
    """The table does not cover exactly what a generator writes."""


def load_map(path: Path = MAP_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def theme_pictures(theme: str, expected_ids: list[str], table: dict | None = None) -> dict[str, str]:
    """Event id -> picture for one by_theme section; the section must name exactly ``expected_ids``."""
    table = table if table is not None else load_map()
    try:
        events = table["by_theme"][theme]["events"]
    except KeyError as exc:
        raise PictureMapError(f"event_picture_map.json has no by_theme.{theme}.events") from exc
    missing = sorted(set(expected_ids) - set(events))
    extra = sorted(set(events) - set(expected_ids))
    if missing or extra:
        raise PictureMapError(f"by_theme.{theme}: missing {missing}, not generated {extra}")
    out: dict[str, str] = {}
    for eid in expected_ids:
        pic = events[eid].get("picture", "")
        if not pic.startswith("GFX_") or pic == PLACEHOLDER:
            raise PictureMapError(f"by_theme.{theme}: {eid} has picture {pic!r}")
        out[eid] = pic
    return out


def superevent_sounds(expected_ids: list[int], table: dict | None = None) -> dict[int, str]:
    """Super-event id -> EVENTSOUND_* name from by_theme.superevents_121_144."""
    table = table if table is not None else load_map()
    try:
        entries = table["by_theme"]["superevents_121_144"]["entries"]
    except KeyError as exc:
        raise PictureMapError("event_picture_map.json has no by_theme.superevents_121_144.entries") from exc
    want = {str(i) for i in expected_ids}
    if set(entries) != want:
        raise PictureMapError(
            f"superevents_121_144: missing {sorted(want - set(entries))}, not generated {sorted(set(entries) - want)}"
        )
    out: dict[int, str] = {}
    for sid in expected_ids:
        snd = entries[str(sid)].get("sound", "")
        if not re.fullmatch(r"EVENTSOUND_\w+", snd):
            raise PictureMapError(f"superevents_121_144: {sid} has sound {snd!r}")
        out[sid] = snd
    return out


_SOUNDEFFECT_RE = re.compile(r"\bsoundeffect\s*=\s*\{", re.I)
_SOUND_RE = re.compile(r"(?<![\w.])sound\s*=\s*\{", re.I)
_NAME_RE = re.compile(r'\bname\s*=\s*"?([\w.\-]+)"?')
_FILE_RE = re.compile(r'\bfile\s*=\s*"([^"]+)"')
_SOUNDS_LIST_RE = re.compile(r"\bsounds\s*=\s*\{([^{}]*)\}", re.S)
_SOUNDS_ITEM_RE = re.compile(r'\bsound\s*=\s*"?([\w.\-]+)"?')


def _block_at(text: str, open_brace: int) -> str:
    depth = 0
    for i in range(open_brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace + 1:i]
    raise ValueError(f"unbalanced braces after offset {open_brace}")


def index_sound_assets(roots: list[Path]) -> tuple[dict[str, list[str]], dict[str, Path | None]]:
    """(soundeffect name -> referenced sound names, sound name -> audio file found or None) over root/sound/*.asset.

    Later roots win, matching how a mod file of the same name replaces the base file."""
    effects: dict[str, list[str]] = {}
    sounds: dict[str, Path | None] = {}
    asset_files: dict[str, Path] = {}
    for root in roots:
        sdir = root / "sound"
        if sdir.is_dir():
            for fp in sorted(sdir.rglob("*.asset")):
                asset_files[fp.relative_to(root).as_posix().lower()] = fp
    for fp in asset_files.values():
        sdir = next(p for p in fp.parents if p.name.lower() == "sound")
        text = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8", errors="replace"))
        for m in _SOUNDEFFECT_RE.finditer(text):
            body = _block_at(text, m.end() - 1)
            nm = _NAME_RE.search(body)
            if nm:
                refs: list[str] = []
                for lst in _SOUNDS_LIST_RE.finditer(body):
                    refs += _SOUNDS_ITEM_RE.findall(lst.group(1))
                effects[nm.group(1)] = refs
        for m in _SOUND_RE.finditer(text):
            body = _block_at(text, m.end() - 1)
            nm, fl = _NAME_RE.search(body), _FILE_RE.search(body)
            if nm and fl:
                audio = fp.parent / fl.group(1)
                sounds[nm.group(1)] = audio if audio.is_file() else (sdir / fl.group(1) if (sdir / fl.group(1)).is_file() else None)
    return effects, sounds


def unresolved_sound_effects(names: list[str], roots: list[Path]) -> list[str]:
    """Names that are not a soundeffect, or whose sounds have no audio file on disk (or an empty one)."""
    effects, sounds = index_sound_assets(roots)
    bad: list[str] = []
    for name in names:
        refs = effects.get(name)
        if not refs:
            bad.append(f"{name}: no soundeffect block")
            continue
        for ref in refs:
            audio = sounds.get(ref)
            if audio is None:
                bad.append(f"{name}: sound {ref} has no audio file")
            elif audio.stat().st_size == 0:
                bad.append(f"{name}: sound {ref} audio file {audio.name} is empty")
    return bad
