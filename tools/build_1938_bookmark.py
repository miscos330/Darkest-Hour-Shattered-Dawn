"""Deterministic generator for the native 1938.9.28 start ("September Plot").

Run it before build_1946_bookmark.py and build_1950_bookmark.py. It writes, each only where 1938 needs it:
  mod/history/states/*      one marked block per changed state (data: start1938_states.py)
  mod/history/countries/*   one marked block per country (effects: start1938_countries.py)
  mod/history/units/DHGE_1938_<TAG>.txt   (start1938_oob.py), loaded by set_oob in the country's block
  baseline/bookmark_1938_states.json, and the entries of assets_base_lock.json and override_receipts.json it touches

Later starts also run the 1938.9.28 blocks, so every effect sits in one `has_start_date < 1939.1.1` guard. That guard is
why the later starts need no write-back. Everything is checked and composed in memory first: wrong input writes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

if __package__:
    from . import start1938_states as state_data
    from .bookmark_industry import (
        MARK38_END, MARK38_START, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from .build_1946_bookmark import (
        STATE_MARK_END, STATE_MARK_START, find_history_close_index, strip_marker_block,
    )
    from .build_1950_bookmark import MARK50_END, MARK50_START, NW_PERMANENT_LOWER
    from .dhge_v630_gencheck import run_check
    from .pdx_parser import Node, check_brace_balance, children_of, get_nodes, parse_text, walk_nodes
else:
    import start1938_states as state_data
    from bookmark_industry import (
        MARK38_END, MARK38_START, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from build_1946_bookmark import (
        STATE_MARK_END, STATE_MARK_START, find_history_close_index, strip_marker_block,
    )
    from build_1950_bookmark import MARK50_END, MARK50_START, NW_PERMANENT_LOWER
    from dhge_v630_gencheck import run_check
    from pdx_parser import Node, check_brace_balance, children_of, get_nodes, parse_text, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
BASE_DIR = ROOT / "release_standalone" / "ShatteredDawn"
MANIFEST_PATH = ROOT / "baseline" / "bookmark_1938_states.json"
LATER_MANIFESTS = tuple(ROOT / "baseline" / f"bookmark_{year}_states.json" for year in (1946, 1950))
ASSETS_LOCK_PATH = ROOT / "baseline" / "assets_base_lock.json"
RECEIPTS_PATH = ROOT / "baseline" / "override_receipts.json"

STATES, COUNTRIES, UNITS = "history/states", "history/countries", "history/units"
START = (1938, 9, 28)
DATE = ".".join(map(str, START))
GUARD_END = "1939.1.1"
GUARD = f"has_start_date < {GUARD_END}"
LATER_MARKS = (STATE_MARK_START, MARK50_START)
UNIT_STEM_RE = re.compile(r"DHGE_1938_([A-Z][A-Z0-9]{2})")
TAG_RE = re.compile(r"[A-Z][A-Z0-9]{2}")
# Fields of a history file; the engine rejects them inside an if. set_oob is written by this builder alone.
NOT_IN_BODIES = {"oob", "set_oob", "capital", "owner", "controller", "buildings"}
SCOPE_WORDS = {"AND", "NOT"}
STATE_KEYS = {
    "state", "transfer_state", "add_state_core", "remove_state_core", "add_state_claim", "remove_state_claim", "goto_state",
}


class BuildError(ValueError):
    """Input that must not reach the game files. Holds every problem found, not only the first."""


@dataclass(frozen=True)
class State:
    rel: str
    text: str
    sid: int
    owner: str
    category: str
    levels: Mapping[str, int]
    bunkers: Mapping[int, int]
    provinces: tuple[int, ...]


def read_file(path: Path) -> str:
    """Text without BOM, with its own line endings; the history files are pure LF or pure CRLF."""
    text = path.read_bytes().decode("utf-8-sig")
    crlf = text.count("\r\n")
    if crlf and crlf != text.count("\n"):
        raise BuildError(f"{path.name}: mixed line endings")
    return text


def encode(text: str, like: str) -> bytes:
    """Bytes of an LF text in the line endings of the file it replaces."""
    return (text.replace("\n", "\r\n") if "\r\n" in like else text).encode("utf-8")


def to_lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def json_bytes(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def baseline_sha256(text: str) -> str:
    """Hash of a state file without any dated bookmark block and blank lines.

    release_standalone cannot serve as the base: after a build it holds this generator's own output.
    """
    body = strip_marker_block(strip_1938_block(to_lf(text)), STATE_MARK_START, STATE_MARK_END)
    body = strip_marker_block(body, MARK50_START, MARK50_END)
    return sha256("\n".join(line.rstrip() for line in body.splitlines() if line.strip()).encode("utf-8"))


def scalar(nodes: list[Node], key: str, where: str) -> str:
    found = [node.value for node in get_nodes(nodes, key) if isinstance(node.value, str)]
    if len(found) != 1:
        raise BuildError(f"{where}: expected one '{key}', found {len(found)}")
    return found[0]


def parse_state(rel: str, text: str) -> State:
    where = Path(rel).name
    roots = get_nodes(parse_text(text), "state")
    if len(roots) != 1:
        raise BuildError(f"{where}: expected one state block")
    body = children_of(roots[0])
    history = [node for block in get_nodes(body, "history") for node in children_of(block)]
    levels: dict[str, int] = {}
    bunkers: dict[int, int] = {}
    for building in (node for block in get_nodes(history, "buildings") for node in children_of(block)):
        if isinstance(building.value, str):
            levels[building.key] = int(building.value)
        else:
            for node in get_nodes(children_of(building), "bunker"):
                bunkers[int(building.key)] = int(node.value)
    return State(
        rel=rel,
        text=text,
        sid=int(scalar(body, "id", where)),
        owner=scalar(history, "owner", where),
        category=scalar(body, "state_category", where),
        levels=levels,
        bunkers=bunkers,
        provinces=tuple(int(node.key or node.value) for block in get_nodes(body, "provinces") for node in children_of(block)),
    )


class World:
    """The 1933 map as the game loads it: mod/ files, then base-only files."""

    @staticmethod
    def content(rel: str) -> Path:
        own = MOD_DIR / rel
        return own if own.is_file() else BASE_DIR / rel

    @cached_property
    def states(self) -> dict[int, State]:
        # The base folder is complete: the standalone build copies mod/ over it.
        names = {path.name for folder in (BASE_DIR, MOD_DIR) for path in (folder / STATES).glob("*.txt")}
        states: dict[int, State] = {}
        for name in sorted(names):
            state = parse_state(f"{STATES}/{name}", read_file(self.content(f"{STATES}/{name}")))
            if state.sid in states:
                raise BuildError(f"state {state.sid} is defined by {states[state.sid].rel} and {state.rel}")
            states[state.sid] = state
        return states

    @cached_property
    def owners(self) -> dict[int, str]:
        """State owners on 1938.9.28."""
        return {sid: state_data.owner_1938(sid, state.owner) for sid, state in self.states.items()}

    @cached_property
    def state_of(self) -> dict[int, int]:
        return {prov: sid for sid, state in self.states.items() for prov in state.provinces}

    @cached_property
    def country_files(self) -> dict[str, str]:
        """Tag -> relative path of its history file."""
        names = {path.name for folder in (BASE_DIR, MOD_DIR) for path in (folder / COUNTRIES).glob("*.txt")}
        files: dict[str, str] = {}
        for name in sorted(names):
            if name[:3] in files:
                raise BuildError(f"two history files for {name[:3]}: {files[name[:3]]} and {name}")
            files[name[:3]] = f"{COUNTRIES}/{name}"
        return files

    @cached_property
    def provinces(self) -> dict[int, tuple[str, bool]]:
        """Province -> (land, sea or lake; coastal)."""
        rows = self.content("map/definition.csv").read_text(encoding="utf-8", errors="replace").splitlines()
        fields = (row.split(";") for row in rows if row[:1].isdigit())
        return {int(f[0]): (f[4], f[5] == "true") for f in fields}

    @cached_property
    def shared_buildings(self) -> set[str]:
        """Buildings that use up a state's building slots."""
        nodes = parse_text(self.content("common/buildings/00_buildings.txt").read_text(encoding="utf-8-sig"))
        kinds = [node for block in get_nodes(nodes, "buildings") for node in children_of(block)]
        return {node.key for node in kinds
                if any(flag.value == "yes" for flag in get_nodes(walk_nodes(children_of(node)), "shares_slots"))}

    @cached_property
    def category_slots(self) -> dict[str, int]:
        nodes = parse_text(self.content("common/state_category/state_category.txt").read_text(encoding="utf-8-sig"))
        kinds = [node for block in get_nodes(nodes, "state_categories") for node in children_of(block)]
        return {node.key: int(scalar(children_of(node), "local_building_slots", node.key)) for node in kinds}

    def slots_used(self, sid: int, factories: Mapping[str, int]) -> int:
        levels = {**self.states[sid].levels, **factories}
        return sum(level for kind, level in levels.items() if kind in self.shared_buildings)


def state_problems(world: World, changes: Mapping[int, state_data.StateChange]) -> Iterable[str]:
    for sid, change in changes.items():
        state = world.states[sid]
        for tag in (change.owner, *change.cores, *change.claims):
            if tag and tag not in world.country_files:
                yield f"state {sid}: unknown tag {tag}"
        if change.factories:
            used, before = world.slots_used(sid, change.factories), world.slots_used(sid, {})
            slots = world.category_slots[state.category]
            if used > max(slots, before):
                yield f"state {sid}: {used} buildings in {slots} slots"
            if change.factories.get("dockyard") and not any(world.provinces[prov][1] for prov in state.provinces):
                yield f"state {sid}: dockyard without a coast"
        for prov, level in change.bunkers.items():
            if prov not in state.provinces:
                yield f"state {sid}: province {prov} is not in this state"
            elif world.provinces[prov][0] != "land":
                yield f"state {sid}: province {prov} is not land"
            if not 0 < level <= state_data.BUNKER_MAX:
                yield f"state {sid}: bunker level {level} in province {prov}"
            if level < state.bunkers.get(prov, 0):
                yield f"state {sid}: province {prov} loses bunkers"
    last_states = {}
    for tag in {state.owner for state in world.states.values()} - set(world.owners.values()):
        last = max(sid for sid, state in world.states.items() if state.owner == tag)
        last_states[last] = tag
    for sid in sorted(set(last_states) ^ set(state_data.PLAIN_HANDOVERS)):
        yield f"state {sid}: PLAIN_HANDOVERS must list the last state of each country that disappears, and no other"
    for tag, table in state_data.FACTORIES.items():
        for sid in table:
            if world.owners[sid] != tag:
                yield f"state {sid}: factories listed for {tag}, owner in 1938 is {world.owners[sid]}"
        total = tuple(sum(column) for column in zip(*table.values()))
        if total != state_data.FACTORY_TOTALS[tag]:
            yield f"{tag}: factories add up to {total}, target {state_data.FACTORY_TOTALS[tag]}"


def body_problems(world: World, tag: str, body: str) -> Iterable[str]:
    """Checks on the effect lines of one country; names of ideas, techs and focuses are tested with that module."""
    where = f"body of {tag}"
    balanced, errors = check_brace_balance(body)
    if not balanced:
        yield f"{where}: {errors[0]}"
        return
    if not body.strip():
        yield f"{where}: empty"
    nodes, rows = parse_text(body), body.splitlines()
    for node in nodes:
        if node.key in NOT_IN_BODIES - {"set_oob"} or re.fullmatch(r"\d+\.\d+\.\d+", node.key or ""):
            yield f"{where}: '{node.key}' does not belong inside the start-date guard"
        if rows[node.line - 1][:1].isspace():
            yield f"{where}: line {node.line} is not indented from zero"
    weights = {id(child) for node in get_nodes(walk_nodes(nodes), "random_list") for child in children_of(node)}
    for node in walk_nodes(nodes):
        key, value = node.key or "", node.value
        if key == "set_oob":
            yield f"{where}: set_oob is written by the builder"
        if key.isdigit() and isinstance(value, list) and id(node) not in weights and int(key) not in world.states:
            yield f"{where}: unknown state {key}"
        if key in STATE_KEYS and isinstance(value, str) and value.isdigit() and int(value) not in world.states:
            yield f"{where}: unknown state {value} in {key}"
        if key == "province" and isinstance(value, str) and value.isdigit() and int(value) not in world.state_of:
            yield f"{where}: unknown province {value}"
        if TAG_RE.fullmatch(key) and key not in SCOPE_WORDS and isinstance(value, list) and key not in world.country_files:
            yield f"{where}: unknown tag {key}"


def subjects(world: World, tag: str) -> set[str]:
    """Tags that the country's own 1933 history makes its subjects; its units may stand there."""
    nodes = list(walk_nodes(parse_text(read_file(world.content(world.country_files[tag])))))
    puppets = {node.value for node in get_nodes(nodes, "puppet") if isinstance(node.value, str)}
    autonomy = {node.value for block in get_nodes(nodes, "set_autonomy") for node in get_nodes(children_of(block), "target")}
    return puppets | autonomy


def unit_problems(world: World, stem: str, tag: str, text: str) -> Iterable[str]:
    balanced, errors = check_brace_balance(text)
    if not balanced:
        yield f"{stem}: {errors[0]}"
        return
    nodes = parse_text(text)
    hosts = {tag} | subjects(world, tag)
    names = [node.value for block in get_nodes(nodes, "division_template") for node in get_nodes(children_of(block), "name")]
    for name in sorted({name for name in names if names.count(name) > 1}):
        yield f"{stem}: template {name} defined twice"

    def ground(prov: str, what: str) -> Iterable[str]:
        sid = world.state_of.get(int(prov)) if prov.isdigit() else None
        if sid is None or world.provinces[int(prov)][0] != "land":
            yield f"{stem}: {what} {prov} is not a land province"
        elif world.owners[sid] not in hosts:
            yield f"{stem}: {what} {prov} belongs to {world.owners[sid]} in 1938"

    units = [node for block in get_nodes(nodes, "units") for node in children_of(block)]
    for division in get_nodes(units, "division"):
        fields = {node.key: node.value for node in children_of(division)}
        if fields.get("division_template") not in names:
            yield f"{stem}: line {division.line}: unknown template {fields.get('division_template')}"
        yield from ground(str(fields.get("location")), f"line {division.line}: location")
    for node in get_nodes(walk_nodes(get_nodes(units, "fleet")), "naval_base"):
        yield from ground(str(node.value), f"line {node.line}: naval base")
    for wing in (node for block in get_nodes(nodes, "air_wings") for node in children_of(block)):
        if (wing.key or "").isdigit() and world.owners.get(int(wing.key)) not in hosts:
            yield f"{stem}: line {wing.line}: air wings in state {wing.key}, owner {world.owners.get(int(wing.key))}"


def dated_block(lines: Iterable[str], indent: str, handover: tuple[str, str] | None = None) -> str:
    """handover: (old owner, new owner). An owner line cannot stand in the guard, so later starts get the old one back."""
    out = [MARK38_START, f"{DATE} = {{"]
    if handover:
        out.append(f"\towner = {handover[1]}")
    out += ["\tif = {", f"\t\tlimit = {{ {GUARD} }}"]
    out += [f"\t\t{line}" if line.strip() else "" for line in lines]
    out += ["\t}", "}"]
    if handover:
        out += [f"{GUARD_END} = {{", f"\towner = {handover[0]}", "}"]
    out.append(MARK38_END)
    return "\n".join(indent + line if line else "" for line in out)


def with_1938_block(text: str, block: str, is_state: bool) -> str:
    """Put the block ahead of whichever later bookmark comes first, else at the end of the history."""
    raw = to_lf(text)
    present = [mark for mark in LATER_MARKS if mark in raw]
    # Without a later block the end mark can never match, so an old block is still replaced in place.
    placed = place_dated_block(raw, block, MARK38_START, MARK38_END, min(present, key=raw.index) if present else LATER_MARKS[0])
    if placed is not None:
        return placed
    if is_state:
        close = find_history_close_index(raw)
        return raw[:close].rstrip() + f"\n\n{block}\n\t" + raw[close:]
    return f"{raw.rstrip()}\n\n{block}\n"


def compose_states(world: World) -> tuple[dict[str, bytes], dict[str, dict]]:
    owners_1933 = {sid: state.owner for sid, state in world.states.items()}
    changes = state_data.state_changes({sid: state.levels for sid, state in world.states.items()}, owners_1933)
    problems = list(state_problems(world, changes))
    if problems:
        raise BuildError("\n".join(problems))
    outputs: dict[str, bytes] = {}
    listed: dict[str, dict] = {}
    for sid, change in changes.items():
        state = world.states[sid]
        handover = (state.owner, change.owner) if change.plain_handover else None
        block = dated_block(state_data.effect_lines(change), "\t\t", handover)
        outputs[state.rel] = encode(with_1938_block(state.text, block, True), state.text)
        listed[state.rel] = {
            "id": sid,
            "owner_1933": state.owner,
            "owner_1938": world.owners[sid],
            "base_sha256": baseline_sha256(state.text),
        }
    return outputs, listed


def compose_countries(world: World, bodies: Mapping[str, str], units: Mapping[str, str]) -> dict[str, bytes]:
    problems: list[str] = []
    oob_of: dict[str, str] = {}
    for stem, text in units.items():
        match = UNIT_STEM_RE.fullmatch(stem)
        if match is None or match[1] not in world.country_files:
            problems.append(f"unit file {stem}: expected DHGE_1938_<TAG> with a known tag")
            continue
        oob_of[match[1]] = stem
        problems += unit_problems(world, stem, match[1], text)
    bodies = {tag: to_lf(body).strip("\n") for tag, body in bodies.items()}
    for tag, body in bodies.items():
        problems += body_problems(world, tag, body) if tag in world.country_files else [f"body for unknown tag {tag}"]
    if problems:
        raise BuildError("\n".join(problems))
    outputs = {f"{UNITS}/{stem}.txt": (to_lf(text).rstrip("\n") + "\n").encode("utf-8") for stem, text in units.items()}
    for tag in sorted(set(bodies) | set(oob_of)):
        rel = world.country_files[tag]
        text = read_file(world.content(rel))
        lines = bodies.get(tag, "")
        lines = preserve_industry_route(strip_1938_block(to_lf(text)), f"{lines}\n", START).splitlines() if lines else []
        if tag in oob_of:
            lines.append(f'set_oob = "{oob_of[tag]}"')
        outputs[rel] = encode(with_1938_block(text, dated_block(lines, ""), False), text)
    return outputs


def stale_files(world: World, outputs: Mapping[str, bytes]) -> dict[str, bytes | None]:
    """Files that carry 1938 content from an earlier run and no longer need it; None means delete."""
    later: set[str] = set(NW_PERMANENT_LOWER)
    for manifest in LATER_MANIFESTS:
        later |= {rel.lower() for rel in json.loads(manifest.read_text(encoding="utf-8"))["states"]}
    stale: dict[str, bytes | None] = {}
    for folder in (STATES, COUNTRIES):
        for path in sorted((MOD_DIR / folder).glob("*.txt")):
            rel = f"{folder}/{path.name}"
            if rel in outputs or MARK38_START.encode() not in path.read_bytes():
                continue
            text = read_file(path)
            if folder == STATES and rel.lower() not in later:
                # Only 1938 had promoted this state, so the base file takes over again, if it is still the base file.
                base = BASE_DIR / rel
                if not base.is_file() or MARK38_START.encode() in base.read_bytes():
                    raise BuildError(f"{rel}: no longer needed in 1938, but the base copy is missing or holds the 1938 block; "
                                     "restore the base file first")
                stale[rel] = None
            else:
                stale[rel] = encode(strip_1938_block(to_lf(text)), text)
    for path in sorted((MOD_DIR / UNITS).glob("DHGE_1938_*.txt")):
        if f"{UNITS}/{path.name}" not in outputs:
            stale[f"{UNITS}/{path.name}"] = None
    return stale


def synced_assets_lock(outputs: Mapping[str, bytes | None]) -> bytes | None:
    """assets_base_lock.json lists base files that mod/ does not override; None when it is already right."""
    lock = json.loads(ASSETS_LOCK_PATH.read_text(encoding="utf-8"))
    files, changed = lock["files"], False
    for rel, data in outputs.items():
        if data is not None and rel in files:
            lock["total_bytes"] -= files.pop(rel)["size"]
            changed = True
        elif data is None and rel.startswith(f"{STATES}/") and rel not in files:
            base = (BASE_DIR / rel).read_bytes()
            files[rel] = {"size": len(base), "sha256": sha256(base)}
            lock["total_bytes"] += len(base)
            changed = True
    if not changed:
        return None
    lock["files"], lock["count"] = dict(sorted(files.items())), len(files)
    return json_bytes(lock)


def synced_receipts(outputs: Mapping[str, bytes | None]) -> bytes | None:
    """override_receipts.json tracks the hash of some country files; None when it is already right."""
    receipts = json.loads(RECEIPTS_PATH.read_text(encoding="utf-8"))
    changed = False
    for rel, entry in receipts["overrides"].items():
        data = outputs.get(rel)
        if data is not None and entry.get("current_sha256") != sha256(data):
            entry["current_sha256"], entry["current_size_bytes"] = sha256(data), len(data)
            changed = True
    return json_bytes(receipts) if changed else None


def compose(bodies: Mapping[str, str], units: Mapping[str, str]) -> dict[Path, bytes | None]:
    """Every file of the 1938 start with its new content; None deletes a file. Reads the disk, writes nothing."""
    world = World()
    state_files, listed = compose_states(world)
    outputs: dict[str, bytes | None] = {**state_files, **compose_countries(world, bodies, units)}
    outputs |= stale_files(world, outputs)
    files = {MOD_DIR / rel: data for rel, data in outputs.items()}
    files[MANIFEST_PATH] = json_bytes({
        "schema_version": 1,
        "bookmark": "DHGE_1938",
        "date": DATE,
        "count": len(listed),
        "states": dict(sorted(listed.items())),
    })
    for path, data in ((ASSETS_LOCK_PATH, synced_assets_lock(outputs)), (RECEIPTS_PATH, synced_receipts(outputs))):
        if data is not None:
            files[path] = data
    return files


def write_files(files: Mapping[Path, bytes | None]) -> None:
    for path, data in files.items():
        if data is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


def main() -> None:
    if __package__:
        from .start1938_countries import country_bodies
        from .start1938_oob import unit_files
    else:
        from start1938_countries import country_bodies
        from start1938_oob import unit_files

    files = compose(country_bodies(), unit_files())
    write_files(files)
    count = {folder: sum(path.parent == MOD_DIR / folder for path in files) for folder in (STATES, COUNTRIES, UNITS)}
    print(f"[build_1938_bookmark] {count[STATES]} states, {count[COUNTRIES]} countries, {count[UNITS]} unit files")


def _cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the 1938.9.28 bookmark files.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        return run_check("build_1938_bookmark", main, ROOT, required=(
            (BASE_DIR / STATES, "reads the standalone state histories; build release_standalone/ShatteredDawn first"),))
    try:
        main()
    except BuildError as exc:
        print(f"[build_1938_bookmark] REFUSED, nothing written:\n{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
