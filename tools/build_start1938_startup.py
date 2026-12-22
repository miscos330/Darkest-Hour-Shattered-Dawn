#!/usr/bin/env python3
"""Generate the two startup effects of the 1938 start that depend on other 1938 data.

  DHGE_s38_startup_focuses_effect      marks the focuses done before 28 September 1938 (start1938_countries.py)
  DHGE_s38_production_counters_effect  tells the automatic production which lines exist (start1938_oob.py)

Nothing is written when a focus or an equipment type is unknown.

    python -X utf8 tools/build_start1938_startup.py           # write the effect file
    python -X utf8 tools/build_start1938_startup.py --check   # compare with the file on disk, write nothing
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path

if __package__:
    from .pdx_parser import children_of, first_scalar, parse_file, parse_text, strip_quotes, walk_nodes
else:
    from pdx_parser import children_of, first_scalar, parse_file, parse_text, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "mod/common/scripted_effects/DHGE_s38_startup_generated_effects.txt"
FOCUS_DIRS = (ROOT / "release_standalone/ShatteredDawn/common/national_focus", ROOT / "mod/common/national_focus")
UNIT_STEM = re.compile(r"DHGE_1938_([A-Z][A-Z0-9]{2})")

# Counter of the automatic production (DHGE_ap_ver_*) by equipment, as DHGE_auto_production_effects.txt sorts them.
COUNTER = {
    "Small_Arms": "1", "Heavy_Weapons": "2", "Support": "3", "Artillery": "4", "Anti_Tank_Gun": "5",
    "Infantry_Support_Gun": "5", "Anti_Aircraft_Gun": "6", "Motorized": "7", "APC": "8", "Light_Tank": "9",
    "Medium_Tank": "10", "Fighter": "11", "Attacker": "12", "Train": "train",
}
# Built by a line, but no counter exists for them.
UNCOUNTED = {"Armored_Car", "Tactical_Bomber", "BB", "CV", "CA", "CL", "DD", "SS"}
# The 1933 values of DHGE_auto_init_effect, for countries whose production lines are still those of 1933.
LINES_1933 = {
    "2": ("GER", "FRA"), "6": ("GER", "ENG", "JAP", "ITA"), "7": ("GER", "SOV", "ENG", "FRA"),
    "9": ("SOV", "ENG", "FRA", "JAP", "ITA"), "5": ("FRA",), "10": ("FRA",), "train": ("FRA",),
    "11": ("SOV", "ENG", "FRA", "USA", "JAP", "ITA", "CHI"),
}


class StartupError(ValueError):
    """The 1938 data names something that does not exist."""


def known_focuses() -> set[str]:
    files = {p.name: p for folder in FOCUS_DIRS for p in folder.glob("*.txt")}
    if not files:
        raise StartupError(f"no focus files below {FOCUS_DIRS[0]}")
    return {
        strip_quotes(first_scalar(children_of(node), "id") or "")
        for path in files.values() for node in walk_nodes(parse_file(path)) if node.key in ("focus", "shared_focus")
    }


def focuses_effect(done: Mapping[str, Iterable[str]], known: set[str]) -> str:
    lines = ["DHGE_s38_startup_focuses_effect = {"]
    for tag, focuses in done.items():
        focuses = list(focuses)
        if missing := [f for f in focuses if f not in known]:
            raise StartupError(f"{tag}: no such focus: {', '.join(missing)}")
        if double := [f for f, n in Counter(focuses).items() if n > 1]:
            raise StartupError(f"{tag}: listed twice: {', '.join(double)}")
        lines += [f"\t{tag} = {{", *(f"\t\tunlock_national_focus = {f}" for f in focuses), "\t}"]
    total = sum(len(list(focuses)) for focuses in done.values())
    return "\n".join([*lines, f'\tlog = "DHGE_S38_STARTUP focuses={total}"', "}", ""])


def counted_lines(stem: str, text: str) -> dict[str, int]:
    """Number of production lines per counter in one unit file."""
    out: Counter[str] = Counter()
    for node in walk_nodes(parse_text(text)):
        if node.key != "add_equipment_production":
            continue
        kinds = [first_scalar(children_of(n), "type") for n in children_of(node) if n.key == "equipment"]
        if len(kinds) != 1 or not kinds[0]:
            raise StartupError(f"{stem}: a production line without one equipment type")
        archetype = strip_quotes(kinds[0]).partition("_equipment")[0]
        if archetype in COUNTER:
            out[COUNTER[archetype]] += 1
        elif archetype not in UNCOUNTED:
            raise StartupError(f"{stem}: unknown equipment {kinds[0]}")
    return {key: out[key] for key in dict.fromkeys(COUNTER.values()) if key in out}


def counters_effect(units: Mapping[str, str]) -> str:
    lines = ["DHGE_s38_production_counters_effect = {"]
    word = "if"
    for stem, text in units.items():
        match = UNIT_STEM.fullmatch(stem)
        if not match:
            raise StartupError(f"{stem}: not a DHGE_1938_<TAG> file name")
        lines += [f"\t{word} = {{", f"\t\tlimit = {{ original_tag = {match[1]} }}"]
        lines += [f"\t\tset_variable = {{ DHGE_ap_ver_{key} = {n} }}" for key, n in counted_lines(stem, text).items()]
        lines.append("\t}")
        word = "else_if"
    own = {UNIT_STEM.fullmatch(stem)[1] for stem in units}
    rest = []
    for key, tags in LINES_1933.items():
        if tags := [t for t in tags if t not in own]:
            asked = " ".join(f"original_tag = {t}" for t in tags)
            asked = f"OR = {{ {asked} }}" if len(tags) > 1 else asked
            rest.append(f"if = {{ limit = {{ {asked} }} set_variable = {{ DHGE_ap_ver_{key} = 1 }} }}")
    if units:
        lines += ["\telse = {", *(f"\t\t{line}" for line in rest), "\t}"]
    else:
        lines += [f"\t{line}" for line in rest]
    return "\n".join([*lines, "}", ""])


def render(done: Mapping[str, Iterable[str]], units: Mapping[str, str], known: set[str]) -> str:
    return "\n".join([
        "# Generated by tools/build_start1938_startup.py from start1938_countries.py and start1938_oob.py. Do not edit.",
        "",
        "# Only marks the focuses: what the 1938 start needs of their rewards is in the countries' history files.",
        focuses_effect(done, known),
        "# Scope: country. Countries without a 1938 unit file still have the production lines of 1933.",
        counters_effect(units),
    ])


def expected() -> bytes:
    if __package__:
        from .start1938_countries import startup_focuses
        from .start1938_oob import unit_files
    else:
        from start1938_countries import startup_focuses
        from start1938_oob import unit_files
    return render(startup_focuses(), unit_files(), known_focuses()).encode("utf-8")


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        data = expected()
    except StartupError as problem:
        print(f"[build_start1938_startup] {problem}", file=sys.stderr)
        return 1
    if argv:
        if not OUT.is_file() or OUT.read_bytes().replace(b"\r\n", b"\n") != data:
            print(f"[build_start1938_startup] {OUT.name} is out of date", file=sys.stderr)
            return 1
        print(f"[build_start1938_startup] {OUT.name} is up to date")
        return 0
    OUT.write_bytes(data)
    print(f"[build_start1938_startup] wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
