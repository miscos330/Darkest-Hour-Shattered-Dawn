"""Deterministic generator for the native 1938.9.28 start ("September Plot").

Run it before build_1946_bookmark.py and build_1950_bookmark.py. It writes, each only where 1938 needs it:
  mod/history/states/*      one marked block per changed state (data: start1938_states.py)
  mod/history/countries/*   one marked block per country (effects: start1938_countries.py and the modules it lists)
  mod/history/units/DHGE_1938_<TAG>.txt   (start1938_oob.py and UNIT_PARTS), loaded by set_oob in the country's block, and
      DHGE_1938_<TAG>_navy.txt by set_naval_oob.
      Any other name, such as DHGE_1938_SPN for the tag the game only knows as a disguise of Spain, has to be loaded
      by a load_oob of the 1938 scripts.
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
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

if __package__:
    from . import start1938_countries as country_data, start1938_oob as unit_data, start1938_states as state_data
    from .bookmark_industry import (
        MARK38_END, MARK38_START, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from .build_1946_bookmark import (
        STATE_MARK_END, STATE_MARK_START, find_history_close_index, strip_marker_block,
    )
    from .build_1950_bookmark import MARK50_END, MARK50_START, NW_PERMANENT_LOWER
    from .dhge_start_gate import CONDITIONS, Fold, parse
    from .dhge_v630_gencheck import run_check
    from .pdx_parser import Node, check_brace_balance, children_of, get_nodes, parse_text, walk_nodes
else:
    import start1938_countries as country_data
    import start1938_oob as unit_data
    import start1938_states as state_data
    from bookmark_industry import (
        MARK38_END, MARK38_START, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from build_1946_bookmark import (
        STATE_MARK_END, STATE_MARK_START, find_history_close_index, strip_marker_block,
    )
    from build_1950_bookmark import MARK50_END, MARK50_START, NW_PERMANENT_LOWER
    from dhge_start_gate import CONDITIONS, Fold, parse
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
UNIT_PARTS = ("start1938_oob_asia", "start1938_oob_spain", "start1938_oob_powers")
UNIT_STEM_RE = re.compile(r"DHGE_1938_([A-Z][A-Z0-9]{2})(_\w+)?")
NAVY = "_navy"  # DHGE_1938_<TAG>_navy: takes the place of a fleet that the older history loads with set_naval_oob
LOAD_OOB_RE = re.compile(r'\bload_oob\s*=\s*"?(\w+)')
# Spain is divided after the history has run, so its map is read from the effect that divides it.
SPAIN_EFFECTS = "common/scripted_effects/DHGE_s38_spain_effects.txt"
SPAIN_START = "DHGE_s38_spain_start_effect"
# These run on the first day too and may make subjects or wars.
START_EFFECTS = {
    "common/scripted_effects/DHGE_s38_world_asia_effects.txt": "DHGE_s38_world_asia_start_effect",
    "common/scripted_effects/DHGE_s38_world_colony_effects.txt": "DHGE_s38_world_colony_start_effect",
}
TAG_RE = re.compile(r"[A-Z][A-Z0-9]{2}")
# Fields of a history file; the engine rejects them inside an if. set_oob is written by this builder alone.
NOT_IN_BODIES = {"oob", "set_oob", "set_naval_oob", "capital", "owner", "controller", "buildings"}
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
    naval_bases: frozenset[int]
    points: Mapping[int, int]
    cores: frozenset[str]
    claims: frozenset[str]
    demilitarised: bool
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
    naval_bases: set[int] = set()
    for building in (node for block in get_nodes(history, "buildings") for node in children_of(block)):
        if isinstance(building.value, str):
            levels[building.key] = int(building.value)
        else:
            for node in get_nodes(children_of(building), "bunker"):
                bunkers[int(building.key)] = int(node.value)
            if get_nodes(children_of(building), "naval_base"):
                naval_bases.add(int(building.key))
    points = [[int(node.key or node.value) for node in children_of(block)] for block in get_nodes(history, "victory_points")]
    return State(
        rel=rel,
        text=text,
        sid=int(scalar(body, "id", where)),
        owner=scalar(history, "owner", where),
        category=scalar(body, "state_category", where),
        levels=levels,
        bunkers=bunkers,
        naval_bases=frozenset(naval_bases),
        points=dict(points),
        cores=frozenset(node.value for node in get_nodes(history, "add_core_of")),
        claims=frozenset(node.value for node in get_nodes(history, "add_claim_by")),
        demilitarised=any(node.value == "yes" for node in get_nodes(history, "set_demilitarized_zone")),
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
    def control(self) -> dict[int, str]:
        """Province -> who holds it on 1938.9.28, once the startup effect has divided Spain."""
        held = {prov: state_data.controller_1938(sid, prov, state.owner)
                for sid, state in self.states.items() for prov in state.provinces}
        path = self.content(SPAIN_EFFECTS)
        effects = {node.key: node.value for node in parse(path.read_text(encoding="utf-8-sig"))} if path.is_file() else {}
        for sid, prov, tag in handed_over(effects, SPAIN_START):
            held |= {prov: tag} if sid is None else dict.fromkeys(self.states[sid].provinces, tag)
        return held

    def holder(self, sid: int) -> str:
        """Who holds most of a state: by victory points, then by provinces. The engine's own rule has not been measured."""
        state = self.states[sid]
        weight: Counter[str] = Counter()
        for prov in state.provinces:
            weight[self.control[prov]] += state.points.get(prov, 0) * 1000 + (self.provinces[prov][0] == "land")
        return weight.most_common(1)[0][0]

    @cached_property
    def aliases(self) -> set[str]:
        """Tags the game only knows as another name of a country, such as SPN."""
        nodes = parse_text(self.content("common/country_tag_aliases/tag_aliases.txt").read_text(encoding="utf-8-sig"))
        return {node.key for node in nodes if node.key}

    @cached_property
    def dynamic_modifiers(self) -> set[str]:
        names = {path.name for folder in (BASE_DIR, MOD_DIR) for path in (folder / "common/dynamic_modifiers").glob("*.txt")}
        return {node.key for name in names
                for node in parse(self.content(f"common/dynamic_modifiers/{name}").read_text(encoding="utf-8-sig"))}

    @cached_property
    def script_units(self) -> set[str]:
        """Unit files that the scripts of this start load by themselves."""
        folders = ("common/scripted_effects", "common/on_actions", "events")
        paths = [path for folder in folders for path in (MOD_DIR / folder).glob("DHGE*s38_*.txt")]
        return {name for path in paths for name in LOAD_OOB_RE.findall(path.read_text(encoding="utf-8-sig"))}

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


def handed_over(effects: Mapping[str, tuple], name: str) -> Iterable[tuple[int | None, int | None, str]]:
    """(state, None, new holder) or (None, province, new holder) for every handover of a scripted effect, in order.

    Knows the forms this project uses: transfer_state = N and transfer_state = PREV, transfer_state_to with the states in
    the limit or as the scope, and set_province_controller. Other limits are not looked at.
    """
    def walk(nodes, country, state, seen):
        for node in nodes:
            key, value = node.key or "", node.value
            if isinstance(value, tuple):
                if key == "limit":
                    continue
                inner, scope = country, state
                if key == "create_dynamic_country":
                    inner = next((n.value for n in value if n.key == "set_cosmetic_tag"), country)
                elif key.isdigit():
                    scope = int(key)
                elif TAG_RE.fullmatch(key) and key not in SCOPE_WORDS:
                    inner = key
                receiver = next((n.value for n in value if n.key == "transfer_state_to"), None)
                if receiver and key.startswith("every_"):
                    listed = [n for block in value if block.key == "limit" for n in flat(block.value) if n.key == "state"]
                    yield from ((int(n.value), None, receiver) for n in listed if n.value.isdigit())
                yield from walk(value, inner, scope, seen)
            elif key == "transfer_state":
                sid = int(value) if value.isdigit() else state if value == "PREV" else None
                if sid is not None:
                    yield sid, None, country
            elif key == "transfer_state_to" and state is not None:
                yield state, None, value
            elif key == "set_province_controller":
                yield None, int(value), country
            elif value == "yes" and key in effects and key not in seen:
                yield from walk(effects[key], country, state, seen | {key})

    def flat(nodes):
        for node in nodes:
            yield node
            if isinstance(node.value, tuple):
                yield from flat(node.value)

    yield from walk(effects.get(name, ()), "", None, frozenset({name}))


def handover_problems(world: World) -> Iterable[str]:
    """Go through the states by number, as the engine does: an effect may never take a country's last state.

    This also finds a country that runs empty half way and is given other states later.
    """
    left = Counter(state.owner for state in world.states.values())
    for sid in sorted(set(state_data.PLAIN_HANDOVERS) - set(world.states)):
        yield f"state {sid}: PLAIN_HANDOVERS names an unknown state"
    for sid in sorted(world.states):
        old, new, plain = world.states[sid].owner, world.owners[sid], sid in state_data.PLAIN_HANDOVERS
        if old == new:
            if plain:
                yield f"state {sid}: PLAIN_HANDOVERS must not list it, {old} keeps it"
            continue
        if plain != (left[old] == 1):
            if plain:
                yield f"state {sid}: {old} has {left[old]} states left, so PLAIN_HANDOVERS must not list it"
            else:
                yield f"state {sid}: {old} has no other state left, so PLAIN_HANDOVERS must list it"
        left[old] -= 1
        left[new] += 1


def control_problems(world: World) -> Iterable[str]:
    alive = set(world.owners.values())
    for sid, control in state_data.PROVINCE_CONTROL.items():
        if sid not in world.states:
            yield f"PROVINCE_CONTROL names unknown state {sid}"
            continue
        listed = [prov for provinces in control.values() for prov in provinces]
        for prov in sorted({prov for prov in listed if listed.count(prov) > 1}):
            yield f"state {sid}: control of province {prov} is given twice"
        for tag, provinces in control.items():
            if tag not in alive:
                yield f"state {sid}: control for {tag}, which has no state in 1938"
            if tag == world.owners[sid]:
                yield f"state {sid}: {tag} owns the state, so its provinces need no entry"
            for prov in provinces:
                if prov not in world.states[sid].provinces:
                    yield f"state {sid}: controlled province {prov} is not in this state"
                elif world.provinces[prov][0] != "land":
                    yield f"state {sid}: controlled province {prov} is a {world.provinces[prov][0]}, not land"


def factory_problems(world: World, factories: Mapping[str, state_data.FactoryTable]) -> Iterable[str]:
    """A table covers the whole country. Factories of 1933 go only where it says (0, 0, 0): left out may be forgotten."""
    for tag, table in factories.items():
        for sid in table:
            if sid in world.owners and world.owners[sid] != tag:
                yield f"state {sid}: factories listed for {tag}, owner in 1938 is {world.owners[sid]}"
        for sid, owner in world.owners.items():
            planned = dict(zip(state_data.FACTORY_TYPES, table.get(sid, (0, 0, 0))))
            lost = [kind for kind, level in planned.items() if level < world.states[sid].levels.get(kind, 0)]
            if owner == tag and lost and table.get(sid) != (0, 0, 0):
                yield f"state {sid}: {tag} would lose {', '.join(lost)} of 1933; list the state with all it has, or with (0, 0, 0)"
        total = tuple(sum(column) for column in zip(*table.values()))
        if tag not in state_data.FACTORY_TOTALS:
            yield f"{tag}: no target in FACTORY_TOTALS"
        elif total != state_data.FACTORY_TOTALS[tag]:
            yield f"{tag}: factories add up to {total}, target {state_data.FACTORY_TOTALS[tag]}"


def state_problems(world: World, changes: Mapping[int, state_data.StateChange]) -> Iterable[str]:
    for sid, change in changes.items():
        state = world.states[sid]
        for tag in (change.owner, *change.cores, *change.claims):
            if tag and tag not in world.country_files:
                yield f"state {sid}: unknown tag {tag}"
        for word, dropped, added, there in (("core", change.drop_cores, change.cores, state.cores),
                                            ("claim", change.drop_claims, change.claims, state.claims)):
            for tag in set(dropped) - there:
                yield f"state {sid}: {tag} has no {word} to lose"
            for tag in set(added) & there:
                yield f"state {sid}: {tag} has this {word} already"
        if change.lift_zone and not state.demilitarised:
            yield f"state {sid}: no demilitarised zone to lift"
        if change.air_base is not None and change.air_base < state.levels.get("air_base", 0):
            yield f"state {sid}: the air base shrinks"
        for name in change.modifiers:
            if name not in world.dynamic_modifiers:
                yield f"state {sid}: unknown dynamic modifier {name}"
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
        if node.key in NOT_IN_BODIES - {"set_oob", "set_naval_oob"} or re.fullmatch(r"\d+\.\d+\.\d+", node.key or ""):
            yield f"{where}: '{node.key}' does not belong inside the start-date guard"
        if rows[node.line - 1][:1].isspace():
            yield f"{where}: line {node.line} is not indented from zero"
    weights = {id(child) for node in get_nodes(walk_nodes(nodes), "random_list") for child in children_of(node)}
    for node in walk_nodes(nodes):
        key, value = node.key or "", node.value
        if key in ("set_oob", "set_naval_oob"):
            yield f"{where}: {key} is written by the builder"
        if key.isdigit() and isinstance(value, list) and id(node) not in weights and int(key) not in world.states:
            yield f"{where}: unknown state {key}"
        if key in STATE_KEYS and isinstance(value, str) and value.isdigit() and int(value) not in world.states:
            yield f"{where}: unknown state {value} in {key}"
        if key == "province" and isinstance(value, str) and value.isdigit() and int(value) not in world.state_of:
            yield f"{where}: unknown province {value}"
        if TAG_RE.fullmatch(key) and key not in SCOPE_WORDS and isinstance(value, list) and key not in world.country_files.keys() | world.aliases:
            yield f"{where}: unknown tag {key}"


def statements(nodes: tuple, scope: str) -> Iterable[tuple[str, str, object]]:
    """(country in scope, key, value) of the folded effects of a country's history, in order; conditions are left out."""
    for key, _op, value in nodes:
        if key == "if_chain":
            for _word, _is, (_test, body) in value:
                yield from statements(body, scope)
        elif key and key.lower() not in CONDITIONS:
            yield scope, key, value
            if isinstance(value, tuple):
                yield from statements(value, key if TAG_RE.fullmatch(key) and key not in SCOPE_WORDS else scope)


def named(value: object, key: str) -> str:
    """One field of a block such as { target = CHI type = x }; a plain value stands for its main field."""
    if isinstance(value, str):
        return value
    return next((v for k, _op, v in value if k == key and isinstance(v, str)), "")


class Diplomacy:
    """Overlords, wars and capitals on 1938.9.28 as the histories write them, those of this run in place of the old ones."""

    def __init__(self, world: World, bodies: Mapping[str, str]):
        self.overlord: dict[str, str] = {}
        self.enemies: dict[str, set[str]] = {}
        self.capital: dict[str, int] = {}
        self.old_fleet: dict[str, str] = {}  # a set_oob of 1938 does not replace a set_naval_oob of 1933
        self.named: list[tuple[str, str, str]] = []  # (body, what it does, tag it names)
        fold = Fold(START)
        for tag, rel in world.country_files.items():
            old = fold.effects(parse(strip_1938_block(to_lf(read_file(world.content(rel))))), dated=True)
            for scope, key, value in statements(old, tag):
                self.note(scope, key, value)
                if key == "set_naval_oob":
                    self.old_fleet[scope] = value
        for tag, body in bodies.items():
            for scope, key, value in statements(fold.effects(parse(body)), tag):
                self.named += [(tag, key, other) for other in self.note(scope, key, value)]
        for rel, name in START_EFFECTS.items():
            path = world.content(rel)
            for node in parse(path.read_text(encoding="utf-8-sig")) if path.is_file() else ():
                if node.key == name:
                    for scope, key, value in statements(fold.effects(node.value), ""):
                        self.named += [(name, key, other) for other in self.note(scope, key, value) if other]

    def note(self, scope: str, key: str, value: object) -> list[str]:
        """Remember one statement; returns the countries it needs."""
        if key in ("set_autonomy", "puppet"):
            subject = named(value, "target")
            self.overlord[subject] = scope
            return [scope, subject]
        if key == "end_puppet" and isinstance(value, str):
            self.overlord.pop(value, None)
            return [value]
        if key in ("declare_war_on", "add_to_war"):
            enemy = named(value, "target" if key == "declare_war_on" else "enemy")
            self.enemies.setdefault(scope, set()).add(enemy)
            self.enemies.setdefault(enemy, set()).add(scope)
            ally = named(value, "targeted_alliance") if key == "add_to_war" else ""
            return [tag for tag in (scope, enemy, ally) if tag]
        if key == "add_to_faction" and isinstance(value, str):
            return [value]
        if key in ("capital", "set_capital"):
            state = named(value, "state")
            if state.isdigit():
                self.capital[scope] = int(state)
            return [scope]
        return []

    def top(self, tag: str) -> str:
        seen = {tag}
        while (above := self.overlord.get(tag)) and above not in seen:
            tag = above
            seen.add(tag)
        return tag

    def host(self, tag: str, holder: str) -> bool:
        """Whether units of a country may stand where the other one holds the ground: the same empire, or the same side."""
        if holder == tag or self.top(holder) == self.top(tag):
            return True
        mine, theirs = self.enemies.get(tag, set()), self.enemies.get(holder, set())
        return bool(mine & theirs) and holder not in mine


def relation_problems(world: World, diplomacy: Diplomacy) -> Iterable[str]:
    alive = set(world.owners.values())
    for tag, what, other in diplomacy.named:
        if other not in alive:
            yield f"{tag}: {what} needs {other}, which has no state in 1938"
    for tag in sorted(alive):
        capital = diplomacy.capital.get(tag)
        if world.owners.get(capital) != tag:
            yield f"{tag}: its capital {capital} belongs to {world.owners.get(capital)} in 1938; its body needs a set_capital"


def unit_problems(world: World, stem: str, tag: str, text: str, diplomacy: Diplomacy, borrowed: str = "") -> Iterable[str]:
    """borrowed: the text of another unit file of the same country, whose templates this one may use."""
    balanced, errors = check_brace_balance(text)
    if not balanced:
        yield f"{stem}: {errors[0]}"
        return
    nodes = parse_text(text)

    def template_names(script: list[Node]) -> list[str]:
        return [node.value for block in get_nodes(script, "division_template") for node in get_nodes(children_of(block), "name")]

    names = template_names(nodes)
    for name in sorted({name for name in names if names.count(name) > 1}):
        yield f"{stem}: template {name} defined twice"
    names += template_names(parse_text(borrowed))

    def ground(prov: str, what: str) -> Iterable[str]:
        if not prov.isdigit() or int(prov) not in world.control or world.provinces[int(prov)][0] != "land":
            yield f"{stem}: {what} {prov} is not a land province"
        elif not diplomacy.host(tag, world.control[int(prov)]):
            yield f"{stem}: {what} {prov} is held by {world.control[int(prov)]} in 1938"

    units = [node for block in get_nodes(nodes, "units") for node in children_of(block)]
    for division in get_nodes(units, "division"):
        fields = {node.key: node.value for node in children_of(division)}
        if fields.get("division_template") not in names:
            yield f"{stem}: line {division.line}: unknown template {fields.get('division_template')}"
        yield from ground(str(fields.get("location")), f"line {division.line}: location")
    for node in get_nodes(walk_nodes(get_nodes(units, "fleet")), "naval_base"):
        prov = str(node.value)
        found = list(ground(prov, f"line {node.line}: naval base"))
        yield from found
        if not found and int(prov) not in world.states[world.state_of[int(prov)]].naval_bases:
            yield f"{stem}: line {node.line}: province {prov} has no naval base"
    for wing in (node for block in get_nodes(nodes, "air_wings") for node in children_of(block)):
        if (wing.key or "").isdigit():
            holder = world.holder(int(wing.key)) if int(wing.key) in world.states else None
            if holder is None or not diplomacy.host(tag, holder):
                yield f"{stem}: line {wing.line}: air wings in state {wing.key}, held by {holder}"


def dated_block(lines: Iterable[str], indent: str, handover: tuple[str, str] | None = None) -> str:
    """handover: (old owner, new owner). An owner line cannot stand in the guard, so later starts get the old one back."""
    out = [MARK38_START, f"{DATE} = {{"]
    if handover:
        out.append(f"\towner = {handover[1]}")
    if body := [f"\t\t{line}" if line.strip() else "" for line in lines]:
        out += ["\tif = {", f"\t\tlimit = {{ {GUARD} }}", *body, "\t}"]
    out.append("}")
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


def compose_states(world: World, factories: Mapping[str, state_data.FactoryTable]) -> tuple[dict[str, bytes], dict[str, dict]]:
    owners_1933 = {sid: state.owner for sid, state in world.states.items()}
    changes = state_data.state_changes({sid: state.levels for sid, state in world.states.items()}, owners_1933, factories)
    problems = [*state_problems(world, changes), *handover_problems(world), *control_problems(world),
                *factory_problems(world, factories)]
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
    bodies = {tag: to_lf(body).strip("\n") for tag, body in bodies.items()}
    for tag, body in bodies.items():
        problems += body_problems(world, tag, body) if tag in world.country_files else [f"body for unknown tag {tag}"]
    if problems:
        raise BuildError("\n".join(problems))  # what follows reads the bodies
    diplomacy = Diplomacy(world, bodies)
    problems += relation_problems(world, diplomacy)
    loaded = world.script_units | {name for body in bodies.values() for name in LOAD_OOB_RE.findall(body)}
    oob_of: dict[str, str] = {}
    navy_of: dict[str, str] = {}
    for stem, text in units.items():
        match = UNIT_STEM_RE.fullmatch(stem)
        if match is None or match[1] not in world.country_files.keys() | world.aliases:
            problems.append(f"unit file {stem}: expected DHGE_1938_<TAG> or DHGE_1938_<TAG>_<NAME> with a known tag")
            continue
        if stem not in loaded:
            if match[2] == NAVY and match[1] in world.country_files:
                navy_of[match[1]] = stem
            elif match[2] or match[1] in world.aliases:
                problems.append(f"unit file {stem}: nothing loads it; it needs a load_oob in a body or a DHGE_s38 script")
            else:
                oob_of[match[1]] = stem
        main_file = units.get(f"DHGE_1938_{match[1]}", "") if match[2] else ""
        problems += unit_problems(world, stem, match[1], text, diplomacy, main_file)
    for tag in sorted(oob_of.keys() & diplomacy.old_fleet.keys() - navy_of.keys()):
        problems.append(f"{tag}: its history loads the fleet {diplomacy.old_fleet[tag]} with set_naval_oob, "
                        f"which only a DHGE_1938_{tag}{NAVY} replaces")
    if problems:
        raise BuildError("\n".join(problems))
    outputs = {f"{UNITS}/{stem}.txt": (to_lf(text).rstrip("\n") + "\n").encode("utf-8") for stem, text in units.items()}
    for tag in sorted(set(bodies) | set(oob_of) | set(navy_of)):
        rel = world.country_files[tag]
        text = read_file(world.content(rel))
        lines = bodies.get(tag, "")
        lines = preserve_industry_route(strip_1938_block(to_lf(text)), f"{lines}\n", START).splitlines() if lines else []
        if tag in oob_of:
            lines.append(f'set_oob = "{oob_of[tag]}"')
        if tag in navy_of:
            lines.append(f'set_naval_oob = "{navy_of[tag]}"')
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


def compose(
    bodies: Mapping[str, str], units: Mapping[str, str], factories: Mapping[str, state_data.FactoryTable] | None = None,
) -> dict[Path, bytes | None]:
    """Every file of the 1938 start with its new content; None deletes a file. Reads the disk, writes nothing."""
    world = World()
    state_files, listed = compose_states(world, state_data.FACTORIES if factories is None else factories)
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


def unit_parts() -> tuple[dict[str, str], dict[str, state_data.FactoryTable]]:
    """Unit files and factory tables of all modules together."""
    units, factories = dict(unit_data.unit_files()), dict(state_data.FACTORIES)
    for name in UNIT_PARTS:
        part = country_data.load_part(name)
        for what, table, more in (("unit file", units, part.unit_files()), ("factories of", factories, part.FACTORIES)):
            if twice := sorted(set(table) & set(more)):
                raise country_data.PartError(f"{name}: {what} {', '.join(twice)} are already given by another module")
            table |= more
    return units, factories


def main() -> None:
    try:
        bodies, (units, factories) = country_data.country_bodies(), unit_parts()
    except country_data.PartError as exc:
        raise BuildError(str(exc)) from exc
    files = compose(bodies, units, factories)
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
