"""State data of the 1938.9.28 start: owners, cores, claims, treaty zones, factories and Czech bunkers.

Data only; build_1938_bookmark.py checks it against the map and writes the state files.
Scope is batch 3 of the design book (docs/反馈/1938九月密谋_设定书_20261222.md, 2.1 and 2.2): Germany with Austria,
Czechoslovakia and Poland, plus two border changes that were over by then. Hatay, Spain, the straits, the colonies and Asia keep their 1933 state until batch 6.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

AUSTRIA = (4, 152, 153, 774, 973, 974, 977, 1197, 1201, 1416, 1651, 1732)
SAAR = 806
# Handed over on 11 July 1938. The other two ports follow after the start: events/DHGE_s38_map_events.txt.
SPIKE_ISLAND = 1282
TREATY_PORTS_LATER = (1283, 1281)
# Awarded to Denmark on 5 April 1933. Norway has neither core nor claim there; the cores are Greenland's.
EAST_GREENLAND = (1096, 1694)

# Austria keeps its own cores, so it can be released again. The Saar already has a German core.
TRANSFERS: dict[int, str] = {**{sid: "GER" for sid in AUSTRIA}, SAAR: "GER", SPIKE_ISLAND: "IRE", **{sid: "DEN" for sid in EAST_GREENLAND}}
# The game crashes when an effect in the history takes a country's last state. The engine goes through the states by
# number, so the last one of each country that disappears changes hands with a plain owner line instead.
PLAIN_HANDOVERS = (SAAR, 1732)
NEW_CORES: dict[int, tuple[str, ...]] = {sid: ("GER",) for sid in AUSTRIA}
NEW_CLAIMS: dict[int, tuple[str, ...]] = {69: ("GER",), 74: ("GER",), 1105: ("GER",), 1406: ("GER",), 72: ("POL",)}

# Rhineland zone of Versailles and Locarno, void since March 1936, and the Saar.
ZONES_LIFTED = (42, 51, SAAR, 807, 808, 809, 961, 1160, 1498)

FACTORY_TYPES = ("industrial_complex", "arms_factory", "dockyard")

# Whole-country targets (civilian, military, dockyard) over the states owned in 1938.
FACTORY_TOTALS: dict[str, tuple[int, int, int]] = {"GER": (100, 90, 15), "CZE": (24, 20, 0), "POL": (26, 16, 2)}

# State levels in 1938, same order; an owned state that is not listed has no factory.
# The spread per state is a design estimate: 1933 levels, then the known industrial regions, inside the free slots.
FACTORIES: dict[str, dict[int, tuple[int, int, int]]] = {
    "GER": {
        5: (1, 1, 0),  # Königsberg
        42: (2, 1, 0),  # Koblenz, Mainz
        50: (3, 3, 0),  # Stuttgart
        51: (5, 5, 0),  # Köln, Düsseldorf
        52: (4, 4, 0),  # München
        53: (1, 1, 0),  # Regensburg
        54: (3, 4, 0),  # Nürnberg, Schweinfurt
        55: (1, 1, 0),  # Kassel
        56: (2, 0, 2),  # Wilhelmshaven
        57: (4, 6, 0),  # Westphalia
        58: (0, 1, 4),  # Kiel
        59: (2, 0, 2),  # Celle, Lüneburg, Cuxhaven
        60: (3, 3, 0),  # Erfurt, Jena
        61: (1, 3, 1),  # Rostock
        62: (1, 1, 1),  # Stettin
        63: (1, 0, 0),
        64: (3, 6, 0),  # Potsdam, Brandenburg, Oranienburg
        65: (7, 5, 0),  # Saxony
        66: (4, 2, 0),  # Breslau
        67: (3, 2, 0),  # Upper Silesia
        68: (1, 0, 0),
        768: (1, 0, 0),
        807: (1, 2, 0),
        808: (3, 3, 0),  # Frankfurt, Darmstadt
        809: (4, 5, 0),  # Ruhr: already one above its slots in 1933, so it cannot grow
        812: (4, 5, 0),  # Magdeburg, Dessau, Leuna
        961: (3, 1, 0),  # Mannheim
        962: (0, 1, 0),
        1044: (2, 4, 0),  # Hannover, Braunschweig
        1057: (4, 6, 0),  # Berlin
        1182: (0, 0, 1),  # Flensburg
        1183: (3, 1, 3),  # Hamburg
        1225: (1, 0, 0),
        1385: (1, 1, 0),
        1498: (3, 0, 0),  # Ludwigshafen
        1523: (1, 2, 1),  # Bremen
        1586: (1, 3, 0),  # Augsburg
        SAAR: (2, 0, 0),
        4: (1, 3, 0),  # Wiener Neustadt
        152: (3, 0, 0),
        153: (1, 0, 0),
        774: (2, 1, 0),  # Leoben, Graz
        973: (1, 0, 0),
        974: (1, 0, 0),
        1197: (3, 1, 0),  # Linz, Steyr
        1651: (2, 2, 0),  # Wien
    },
    "CZE": {
        9: (3, 8, 0),  # Praha, Plzeň
        69: (4, 0, 0),  # Ústí, Liberec
        70: (3, 2, 0),  # Bratislava
        71: (2, 0, 0),
        72: (1, 0, 0),
        74: (1, 1, 0),
        75: (4, 4, 0),  # Brno, Ostrava, Zlín
        664: (3, 0, 0),
        1107: (2, 3, 0),  # Váh valley
        1383: (1, 2, 0),
    },
    "POL": {
        10: (3, 4, 0),  # Warszawa
        86: (3, 1, 0),  # Poznań
        87: (3, 0, 0),  # Łódź
        88: (3, 3, 0),  # Kraków, Tarnów, Mielec, Rzeszów
        90: (1, 3, 0),  # Radom, Kielce
        91: (2, 0, 0),
        92: (2, 1, 0),  # Lublin, Kraśnik
        97: (1, 0, 0),
        766: (3, 1, 0),  # Katowice
        798: (2, 1, 2),  # Gdynia
        805: (1, 0, 0),
        1170: (1, 0, 0),
        1175: (1, 0, 0),
        1489: (0, 2, 0),
    },
}

BUNKER_MAX = 4  # leaves room for the fortress focuses and the race to finish the line

# state -> province -> level. Book 2.2: the line towards Silesia at 4, south and west at 1-2.
BUNKERS: dict[int, dict[int, int]] = {
    69: {
        11414: 4,  # Trutnov
        9414: 2, 14680: 2, 11432: 2,  # Liberec, Děčín, Ústí
        3418: 1, 3585: 1, 6470: 2, 9555: 2, 424: 1,  # Most, Chomutov, Karlovy Vary, Tachov, Stříbro
    },
    9: {16860: 4},  # Náchod gap between Trutnov and Šumperk
    74: {445: 4, 15107: 4, 6562: 4},  # Šumperk, Frývaldov, Opava
    75: {6590: 4, 11511: 1},  # Ostrava; Lower Austria border
    1105: {557: 2, 11525: 1},  # Znojmo, Nová Bystřice
    1406: {7857: 1, 5283: 1, 543: 1},
    70: {9692: 1},  # Bratislava bridgehead
    664: {3565: 1, 3716: 1, 6561: 1, 6573: 1, 9537: 1, 11679: 1, 16777: 1},  # Hungarian border
}


@dataclass(frozen=True)
class StateChange:
    """What the 1938 block of one state does, in the order the effects are written."""

    lift_zone: bool = False
    owner: str | None = None
    plain_handover: bool = False
    cores: tuple[str, ...] = ()
    claims: tuple[str, ...] = ()
    factories: dict[str, int] = field(default_factory=dict)
    bunkers: dict[int, int] = field(default_factory=dict)


def _all_state_ids() -> set[int]:
    built = {sid for table in FACTORIES.values() for sid in table}
    return set(TRANSFERS) | set(NEW_CORES) | set(NEW_CLAIMS) | set(ZONES_LIFTED) | set(BUNKERS) | built


def owner_1938(sid: int, owner_1933: str) -> str:
    return TRANSFERS.get(sid, owner_1933)


def state_changes(
    levels_1933: Mapping[int, Mapping[str, int]], owners_1933: Mapping[int, str]
) -> dict[int, StateChange]:
    """The changes of every state that differs from 1933; unchanged factory levels are left out."""
    changes: dict[int, StateChange] = {}
    building_states = {sid for sid, owner in owners_1933.items() if owner_1938(sid, owner) in FACTORIES}
    for sid in sorted(_all_state_ids() | building_states):
        if sid not in owners_1933:
            raise ValueError(f"1938 data names unknown state {sid}")
        table = FACTORIES.get(owner_1938(sid, owners_1933[sid]))
        factories = {}
        if table is not None:
            target = dict(zip(FACTORY_TYPES, table.get(sid, (0, 0, 0))))
            factories = {kind: level for kind, level in target.items() if level != levels_1933[sid].get(kind, 0)}
        change = StateChange(
            lift_zone=sid in ZONES_LIFTED,
            owner=TRANSFERS.get(sid),
            plain_handover=sid in PLAIN_HANDOVERS,
            cores=NEW_CORES.get(sid, ()),
            claims=NEW_CLAIMS.get(sid, ()),
            factories=factories,
            bunkers=BUNKERS.get(sid, {}),
        )
        if change != StateChange():
            changes[sid] = change
    return changes


def effect_lines(change: StateChange) -> list[str]:
    """Effects inside the start-date guard. The zone goes first: it disables military buildings."""
    lines = ["set_demilitarized_zone = no"] if change.lift_zone else []
    if change.owner and not change.plain_handover:
        lines.append(f"{change.owner} = {{ transfer_state = PREV }}")
    lines += [f"add_core_of = {tag}" for tag in change.cores]
    lines += [f"add_claim_by = {tag}" for tag in change.claims]
    lines += [f"set_building_level = {{ type = {kind} level = {level} instant_build = yes }}"
              for kind, level in change.factories.items()]
    lines += [f"set_building_level = {{ type = bunker level = {level} province = {prov} instant_build = yes }}"
              for prov, level in change.bunkers.items()]
    return lines
