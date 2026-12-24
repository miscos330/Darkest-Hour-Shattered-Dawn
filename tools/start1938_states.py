"""State data of the 1938.9.28 start: owners, control, cores, claims, treaty zones, factories and Czech forts.

Data only; build_1938_bookmark.py checks it against the map and writes the state files.
Europe follows the design book (docs/反馈/1938九月密谋_设定书_20261222.md, 2.1 and 2.2). The war in China, the colonies and
the Chaco follow the plan of batch 6 (work/start1938_batch6/方案.md) and its surveys of the map.

Not here: Spain, which is divided by a startup effect; the forts and state modifiers in China and the claim of the New
Fourth Army on northern Jiangsu, which DHGE_s38_world_asia_start_effect gives; the straits and Leticia, which
DHGE_v650_later_start_fixups_on_actions.txt settles for this start too. The factories of the great powers, Japan and China
come from their unit modules.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

FactoryTable = Mapping[int, tuple[int, int, int]]

AUSTRIA = (4, 152, 153, 774, 973, 974, 977, 1197, 1201, 1416, 1651, 1732)
SAAR = 806
# Handed over on 11 July 1938. The other two ports follow after the start: events/DHGE_s38_map_events.txt.
SPIKE_ISLAND = 1282
TREATY_PORTS_LATER = (1283, 1281)
# Awarded to Denmark on 5 April 1933. Norway has neither core nor claim there; the cores are Greenland's.
EAST_GREENLAND = (1096, 1694)

# Austria keeps its own cores, so it can be released again. The Saar already has a German core.
EUROPE: dict[int, str] = {
    **{sid: "GER" for sid in AUSTRIA}, SAAR: "GER", SPIKE_ISLAND: "IRE", **{sid: "DEN" for sid in EAST_GREENLAND},
}

# Italian East Africa of 1936: Ethiopia, Eritrea and Somalia under one viceroy. All of them keep their cores, so that
# the end of the empire can give them back.
ETHIOPIA = (271, 875, 876, 877, 878, 879, 880, 1063, 1431, 1432, 1433, 1434, 1435, 1661, 1662)
ERITREA = (550, 1049, 1050)
SOMALIA = (559, 1042, 1043, 1045, 1046)
# Separated from India on 1 April 1937. Aden went the same way, but the colonial startup script gives 659 to its own
# country whoever holds it, so a handover here would never be seen.
BURMA = (288, 640, 906, 1307, *range(1531, 1541), 1542, 1592, 1603)
HATAY = 803  # republic since 2 September 1938
# In Paraguayan hands since 1935; the peace of 21 July 1938 left only the exact line to the arbitrators.
ALTO_CHACO, BAJO_CHACO, CHACO_NORTH = 688, 1400, 1040
LETICIA = 1430
OVERSEAS: dict[int, str] = {
    **{sid: "AOI" for sid in (*ETHIOPIA, *ERITREA, *SOMALIA)}, **{sid: "BRM" for sid in BURMA}, HATAY: "HAT", ALTO_CHACO: "PAR",
}

SHANGHAI = 868
# Who holds which state of China, by whole states; the front inside a state is in PROVINCE_CONTROL. The warlords that had
# lost or handed over their provinces by 1938 disappear, but their cores stay: later content releases them.
CHINA_BY_OWNER: dict[str, tuple[int, ...]] = {
    "MAN": (610,),
    "NCG": (597, 608, 609, 614, 743, 1034, 1446, 1559),
    "SCG": (611,),
    "NSG": (825,),
    "MEN": (612, 826, 827),
    "NRG": (613, SHANGHAI, 1620),
    "PRC": (622, 1541),  # Yan'an, and the base in the Wutai mountains behind the Japanese lines
    "N4A": (749,),
    "XIJ": (760, 829, 1759),
    "QIH": (860,),
    "CHI": (
        833,  # from YUL
        591, 592, 593, 832, 1094, 1516,  # from GND
        603, 748, 1031, 1626, 1627,  # from GUZ
        602, 750,  # from HNN
        744, 756,  # from NWB
        283, 828, 920,  # from GSU
        605, 753, 874, 912, 1417,  # from SCP
        863,  # from XIK
        861, 862, 901, 902, 909, 1525,  # from PRC, given up in the Long March
    ),
}
CHINA: dict[int, str] = {sid: tag for tag, sids in CHINA_BY_OWNER.items() for sid in sids}

TRANSFERS: dict[int, str] = {**EUROPE, **OVERSEAS, **CHINA}
# The game crashes when an effect in the history takes a country's last state. The engine goes through the states by
# number, so the last one of each country that disappears changes hands with a plain owner line instead.
PLAIN_HANDOVERS = (
    SAAR, 1732,  # SAR, AUS
    1662,  # ETH
    1759, 750, 756, 833, 920, 1417, 1446, 1516, 1559, 1627,  # TNG HNN NWB YUL GSU SCP SHD GND NEA GUZ
)
# Mengjiang's three states are its cores already, and so are the Burmese ones.
NEW_CORES: dict[int, tuple[str, ...]] = {
    **{sid: ("GER",) for sid in AUSTRIA},
    **{sid: (tag,) for tag in ("NCG", "SCG", "NSG", "NRG", "N4A") for sid in CHINA_BY_OWNER[tag]},
    HATAY: ("HAT",),
}
LOST_CORES: dict[int, tuple[str, ...]] = {ALTO_CHACO: ("BOL",), BAJO_CHACO: ("BOL",)}
NEW_CLAIMS: dict[int, tuple[str, ...]] = {
    69: ("GER",), 74: ("GER",), 1105: ("GER",), 1406: ("GER",), 72: ("POL",), **{sid: ("AOI",) for sid in ETHIOPIA},
}
# Settled by the Rio Protocol of May 1934 and by the Chaco peace.
LOST_CLAIMS: dict[int, tuple[str, ...]] = {LETICIA: ("PRU",), CHACO_NORTH: ("PAR",)}

ZONES_LIFTED = (
    42, 51, SAAR, 807, 808, 809, 961, 1160, 1498,  # Versailles and Locarno, void since March 1936, and the Saar
    HATAY,  # French and Turkish troops had stood there since July
    SHANGHAI,  # truce of 1932, void since August 1937
    920,  # southern Gansu, once the buffer between warlords
    1073, 1074,  # Najran and Jizan, Saudi without reserve since the treaty of Taif in 1934
)

# state -> tag -> provinces it holds in a state that belongs to somebody else. What is not listed is held by the owner.
# Line of late September 1938. 7035 was back in Chinese hands since August; it stays Japanese because Jiujiang would be
# cut off by land without it. 10017 has no source of its own and only links two occupied places.
PROVINCE_CONTROL: dict[int, dict[str, tuple[int, ...]]] = {
    596: {"JAP": (7191, 4042, 7120)},  # Hangzhou, Jiaxing
    598: {"JAP": (12055, 7025)},  # Xuzhou
    600: {"JAP": (1628,)},  # Jiujiang
    606: {"JAP": (7222, 12036, 10008, 10064, 4148, 1001, 7094, 10017)},  # Hefei, Lu'an: all of its land
    # Xinxiang, Kaifeng, Shangqiu, Huangchuan
    607: {"JAP": (4144, 4058, 7074, 4114, 1139, 4606, 7656, 7085, 10098, 9995, 10434)},
    615: {"JAP": (4174, 12344, 12078, 4469, 10507)},  # Taiyuan, Jinzhong, Xinzhou, Shuozhou
    620: {"JAP": (7637,)},  # Huangmei, Guangji
    749: {"JAP": (1083, 1099, 4105, 12061, 11994, 7035)},  # Anqing, Wuhu, Xuancheng
    905: {"JAP": (4634, 1034, 1575)},  # Linfen, Yuncheng
    1002: {"JAP": (7071,)},  # Xiamen
    1482: {"JAP": (14792,)},  # Kinmen
    1621: {"JAP": (4001, 4091, 11928)},  # Yangzhou, Nantong
    1622: {"JAP": (11916, 1161, 11973, 1121)},  # Bengbu, Suzhou, Huaibei
}
# True: the state files set the control. False: they leave it out, and startup_control_effect() gives the same data as the
# text of a scripted effect. Which one the game accepts beside the units of the start can only be seen live.
CONTROL_IN_STATE_HISTORY = True
CONTROL_EFFECT = "DHGE_s38_province_control_effect"

# Dynamic modifiers of a state. Empty while DHGE_s38_world_asia_start_effect gives those of the war in China.
STATE_MODIFIERS: dict[int, tuple[str, ...]] = {}

FACTORY_TYPES = ("industrial_complex", "arms_factory", "dockyard")

# Whole-country targets (civilian, military, dockyard) over the states owned in 1938. Those below the first line belong to
# tables in the unit modules, FACTORIES in start1938_oob_powers.py and start1938_oob_asia.py.
FACTORY_TOTALS: dict[str, tuple[int, int, int]] = {
    "GER": (100, 90, 15), "CZE": (24, 20, 0), "POL": (26, 16, 2),
    "ENG": (54, 39, 26), "FRA": (62, 32, 12), "ITA": (30, 30, 12), "SOV": (65, 68, 5), "USA": (195, 25, 28), "HUN": (15, 10, 0),
    "JAP": (70, 70, 17), "CHI": (26, 27, 0), "MAN": (11, 5, 0), "NCG": (9, 1, 0), "NRG": (6, 0, 1),
}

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

# Wuhan and Chengdu, the main airfields of the Chinese and of the Soviet volunteers; the map of 1933 has none there.
AIR_BASES: dict[int, int] = {620: 2, 863: 2}


@dataclass(frozen=True)
class StateChange:
    """What the 1938 block of one state does, in the order the effects are written."""

    lift_zone: bool = False
    owner: str | None = None
    plain_handover: bool = False
    drop_cores: tuple[str, ...] = ()
    cores: tuple[str, ...] = ()
    drop_claims: tuple[str, ...] = ()
    claims: tuple[str, ...] = ()
    factories: dict[str, int] = field(default_factory=dict)
    air_base: int | None = None
    bunkers: dict[int, int] = field(default_factory=dict)
    modifiers: tuple[str, ...] = ()
    province_controllers: dict[str, tuple[int, ...]] = field(default_factory=dict)


def _all_state_ids(factories: Mapping[str, FactoryTable]) -> set[int]:
    built = {sid for table in factories.values() for sid in table}
    tables = (TRANSFERS, NEW_CORES, LOST_CORES, NEW_CLAIMS, LOST_CLAIMS, ZONES_LIFTED, BUNKERS, AIR_BASES, STATE_MODIFIERS,
              PROVINCE_CONTROL)
    return built.union(*tables)


def owner_1938(sid: int, owner_1933: str) -> str:
    return TRANSFERS.get(sid, owner_1933)


def controller_1938(sid: int, province: int, owner_1933: str) -> str:
    """Who holds a province on the first day. Spain is not in this data; the builder adds its startup effect."""
    for tag, provinces in PROVINCE_CONTROL.get(sid, {}).items():
        if province in provinces:
            return tag
    return owner_1938(sid, owner_1933)


def state_changes(
    levels_1933: Mapping[int, Mapping[str, int]],
    owners_1933: Mapping[int, str],
    factories_1938: Mapping[str, FactoryTable] | None = None,
) -> dict[int, StateChange]:
    """The changes of every state that differs from 1933; unchanged factory levels are left out.

    factories_1938: the tables of every country, those of the unit modules included; without it only the ones above.
    """
    tables = FACTORIES if factories_1938 is None else factories_1938
    changes: dict[int, StateChange] = {}
    building_states = {sid for sid, owner in owners_1933.items() if owner_1938(sid, owner) in tables}
    for sid in sorted(_all_state_ids(tables) | building_states):
        if sid not in owners_1933:
            raise ValueError(f"1938 data names unknown state {sid}")
        table = tables.get(owner_1938(sid, owners_1933[sid]))
        factories = {}
        if table is not None:
            target = dict(zip(FACTORY_TYPES, table.get(sid, (0, 0, 0))))
            factories = {kind: level for kind, level in target.items() if level != levels_1933[sid].get(kind, 0)}
        change = StateChange(
            lift_zone=sid in ZONES_LIFTED,
            owner=TRANSFERS.get(sid),
            plain_handover=sid in PLAIN_HANDOVERS,
            drop_cores=LOST_CORES.get(sid, ()),
            cores=NEW_CORES.get(sid, ()),
            drop_claims=LOST_CLAIMS.get(sid, ()),
            claims=NEW_CLAIMS.get(sid, ()),
            factories=factories,
            air_base=AIR_BASES.get(sid),
            bunkers=BUNKERS.get(sid, {}),
            modifiers=STATE_MODIFIERS.get(sid, ()),
            province_controllers=PROVINCE_CONTROL.get(sid, {}) if CONTROL_IN_STATE_HISTORY else {},
        )
        if change != StateChange():
            changes[sid] = change
    return changes


def control_line(tag: str, provinces: tuple[int, ...]) -> str:
    return f"{tag} = {{ {' '.join(f'set_province_controller = {prov}' for prov in provinces)} }}"


def effect_lines(change: StateChange) -> list[str]:
    """Effects inside the start-date guard. The zone goes first: it disables military buildings. Control goes last:
    a handover gives the new owner every province."""
    lines = ["set_demilitarized_zone = no"] if change.lift_zone else []
    if change.owner and not change.plain_handover:
        lines.append(f"{change.owner} = {{ transfer_state = PREV }}")
    lines += [f"remove_core_of = {tag}" for tag in change.drop_cores]
    lines += [f"add_core_of = {tag}" for tag in change.cores]
    lines += [f"remove_claim_by = {tag}" for tag in change.drop_claims]
    lines += [f"add_claim_by = {tag}" for tag in change.claims]
    lines += [f"set_building_level = {{ type = {kind} level = {level} instant_build = yes }}"
              for kind, level in change.factories.items()]
    if change.air_base is not None:
        lines.append(f"set_building_level = {{ type = air_base level = {change.air_base} instant_build = yes }}")
    lines += [f"set_building_level = {{ type = bunker level = {level} province = {prov} instant_build = yes }}"
              for prov, level in change.bunkers.items()]
    lines += [f"add_dynamic_modifier = {{ modifier = {name} }}" for name in change.modifiers]
    lines += [control_line(tag, provinces) for tag, provinces in change.province_controllers.items()]
    return lines


def startup_control_effect() -> str:
    """PROVINCE_CONTROL as a scripted effect, for the case that the state history cannot carry it.

    Call it in any country's scope before units are loaded by effect.
    """
    held: dict[str, list[tuple[int, tuple[int, ...]]]] = {}
    for sid, control in sorted(PROVINCE_CONTROL.items()):
        for tag, provinces in control.items():
            held.setdefault(tag, []).append((sid, provinces))
    lines = [f"{CONTROL_EFFECT} = {{"]
    for tag, states in held.items():
        lines.append(f"\t{tag} = {{")
        for sid, provinces in states:
            lines += [f"\t\tset_province_controller = {prov}  # state {sid}" for prov in provinces]
        lines.append("\t}")
    return "\n".join([*lines, "}"]) + "\n"
