"""Armies, air forces, navies and factories of the other powers on 28 September 1938.

ENG NZL FRA ITA SOV USA HUN BOL SIA AOI ETH. build_1938_bookmark.py writes the texts of unit_files(); FACTORIES has the
format of start1938_states.FACTORIES; bodies() holds the technologies the units need and the laws of 1938.

Every army and fleet is read from its 1933 file and then changed, so a later edit of that file carries over. What
changes follows work/start1938_batch6/scout_forces.md and rulings 18 and 20 to 22 of 方案.md. Numbers of aircraft,
readiness, stockpiles, production lines and the split of the factories over the states are design values; the bases of
the added ships are a reconstruction from the known stations.

Facts about the older files that shaped this module:
- The 1933 files of France and Britain already hold the divisions their reserve events load at the outbreak of war,
  so each of them would stand on the map twice. They are left out here (ruling 21).
- FRA_Série_A and FRA_Série_B name templates without defining them: the names must stay.
- The name lists of the Soviet Union, Italy and Germany open and close with the start date, so the lists of 1933
  cannot be used here.
- The commanders in the 1933 files are those of 1933, so the divisions get none.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from typing import Callable, Iterable

if __package__:
    from . import start1938_oob as oob
    from .pdx_parser import Node, children_of, first_scalar, get_nodes, strip_quotes
    from .start1938_oob import Fleet, Force, Line, Ship, TaskForce, Template, Unit, built, columns, support
else:
    import start1938_oob as oob
    from pdx_parser import Node, children_of, first_scalar, get_nodes, strip_quotes
    from start1938_oob import Fleet, Force, Line, Ship, TaskForce, Template, Unit, built, columns, support

RESERVE_FILES = {"FRA": ("FRA_Série_A", "FRA_Série_B"), "ENG": ("ENG_TA_WW2_Second_Line",)}


# ------------------------------------------------------------------------------------------------ model
@dataclass(frozen=True)
class PowerTemplate(Template):
    extra: tuple[str, ...] = ()  # further lines, as in the older file


@dataclass(frozen=True)
class PowerUnit(Unit):
    extra: tuple[str, ...] = ()


@dataclass(frozen=True)
class Power(Force):
    equipment_owner: str | None = None  # builder of the ships and aircraft, if it is another country


@dataclass(frozen=True)
class Old:
    """The 1933 file of a country."""
    templates: dict[str, PowerTemplate]
    units: tuple[PowerUnit, ...]
    fleets: tuple[Fleet, ...]


# ------------------------------------------------------------------------------- reading the older files
def _source(node: Node) -> str:
    if isinstance(node.value, list):
        inner = " ".join(_source(n) for n in node.value)
        return f"{node.key} = {{ {inner} }}" if node.key else f"{{ {inner} }}"
    return f"{node.key} {node.op or '='} {node.value}" if node.key else str(node.value)


def _extra(fields: Iterable[Node], known: set[str]) -> tuple[str, ...]:
    return tuple(_source(n) for n in fields if n.key not in known)


TEMPLATE_FIELDS = {"name", "division_names_group", "regiments", "support", "is_locked", "priority"}
UNIT_FIELDS = {"name", "division_name", "location", "division_template", "start_experience_factor",
               "start_equipment_factor", "officer", "force_equipment_variants"}


def read_units(stem: str) -> tuple[PowerUnit, ...]:
    out = []
    for block in get_nodes(oob._nodes(stem), "units"):
        for division in get_nodes(children_of(block), "division"):
            fields = children_of(division)
            numbered = get_nodes(fields, "division_name")
            name = first_scalar(fields, "name")
            out.append(PowerUnit(
                strip_quotes(first_scalar(fields, "division_template")),
                int(first_scalar(fields, "location") or 0),
                float(first_scalar(fields, "start_experience_factor") or 0),
                float(first_scalar(fields, "start_equipment_factor") or 1),
                int(first_scalar(children_of(numbered[0]), "name_order") or 0) if numbered else None,
                strip_quotes(name) if name else None,
                tuple(n.key or "" for v in get_nodes(fields, "force_equipment_variants") for n in children_of(v)),
                extra=_extra(fields, UNIT_FIELDS),
            ))
    return tuple(out)


def read_fleets(stem: str) -> tuple[Fleet, ...]:
    ships = oob.read_ships(stem)
    return tuple(
        Fleet(
            strip_quotes(first_scalar(children_of(fleet), "name")),
            int(first_scalar(children_of(fleet), "naval_base") or 0),
            tuple(
                TaskForce(
                    strip_quotes(first_scalar(children_of(force), "name")),
                    int(first_scalar(children_of(force), "location") or 0),
                    tuple(ships[strip_quotes(first_scalar(children_of(ship), "name"))]
                          for ship in get_nodes(children_of(force), "ship")),
                )
                for force in get_nodes(children_of(fleet), "task_force")
            ),
        )
        for block in get_nodes(oob._nodes(stem), "units")
        for fleet in get_nodes(children_of(block), "fleet")
    )


def read_template(stem: str, name: str) -> PowerTemplate:
    base = oob.read_template(stem, name)
    node = next(n for n in get_nodes(oob._nodes(stem), "division_template")
                if strip_quotes(first_scalar(children_of(n), "name")) == name)
    return PowerTemplate(**vars(base), extra=_extra(children_of(node), TEMPLATE_FIELDS))


def read_old(stem: str) -> Old:
    names = [strip_quotes(first_scalar(children_of(n), "name")) for n in get_nodes(oob._nodes(stem), "division_template")]
    return Old({name: read_template(stem, name) for name in names}, read_units(stem), read_fleets(stem))


# -------------------------------------------------------------------------------- changing the older army
def without_reserves(units: tuple[PowerUnit, ...], tag: str) -> tuple[PowerUnit, ...]:
    """The reserve files sometimes use another template name for the same division, so number and place decide."""
    reserves = {(number, province) for stem in RESERVE_FILES[tag] for _, number, province in oob.read_divisions(stem)}
    return tuple(u for u in units if (u.number, u.location) not in reserves)


def change(units: Iterable[PowerUnit], what: str, pick: Callable[[PowerUnit], bool], **fields: object) -> tuple[PowerUnit, ...]:
    units = tuple(units)
    if not any(map(pick, units)):
        raise ValueError(f"no division of the 1933 file fits: {what}")
    return tuple(replace(u, **fields) if pick(u) else u for u in units)


def remove(units: Iterable[PowerUnit], what: str, pick: Callable[[PowerUnit], bool]) -> tuple[PowerUnit, ...]:
    units = tuple(units)
    kept = tuple(u for u in units if not pick(u))
    if len(kept) == len(units):
        raise ValueError(f"no division of the 1933 file fits: {what}")
    return kept


def of(template: str, *numbers: int) -> Callable[[PowerUnit], bool]:
    return lambda u: u.template == template and (not numbers or u.number in numbers)


# ------------------------------------------------------------------------------- changing the older fleet
SHIP_KIND = {"BB": "battleship", "BC": "battle_cruiser", "CV": "carrier", "CA": "heavy_cruiser", "CL": "light_cruiser",
             "DD": "destroyer", "SS": "submarine"}


def ships(equipment: str, names: str, prefix: str = "") -> tuple[Ship, ...]:
    """names: separated by commas. equipment: short form such as DD_1936."""
    hull, year = equipment.split("_")
    return tuple(Ship(prefix + name.strip(), SHIP_KIND[hull], f"{hull}_equipment_{year}") for name in names.split(","))


def refit(fleets: tuple[Fleet, ...], *, leave: str = "", newer: dict[str, str] | None = None,
          join: dict[str, tuple[Ship, ...]] | None = None) -> tuple[Fleet, ...]:
    """leave: ships to drop. newer: ship -> equipment. join: task force -> ships that enter it."""
    gone = {n.strip() for n in leave.split(",") if n.strip()}
    newer, join = newer or {}, join or {}
    present = {s.name for f in fleets for t in f.task_forces for s in t.ships}
    unknown = sorted((gone | set(newer)) - present) + sorted(set(join) - {t.name for f in fleets for t in f.task_forces})
    if unknown:
        raise ValueError(f"not in the 1933 file: {unknown}")
    out = []
    for fleet in fleets:
        forces = tuple(
            replace(t, ships=tuple(replace(s, equipment=newer.get(s.name, s.equipment)) for s in t.ships
                                   if s.name not in gone) + join.get(t.name, ()))
            for t in fleet.task_forces)
        forces = tuple(t for t in forces if t.ships)
        if forces:
            out.append(replace(fleet, task_forces=forces))
    return tuple(out)


# ---------------------------------------------------------------------------------------------- Britain
def britain() -> Power:
    old = read_old("ENG_1933")
    cavalry = of("Cavalry Brigade", 1, 2)
    units = without_reserves(old.units, "ENG")
    units = change(units, "divisions at home", of("Infantry Division", 1, 2), equipment=0.75)
    units = change(units, "divisions at home", of("Infantry Division", 3, 4, 5), equipment=0.55)
    # Formed from these brigades in November 1937; the name list would call it "1st Armoured Division".
    mobile = PowerTemplate("Mobile Division 1938", "ENG_ARM_01", columns(
        ("light_armor",) * 5, ("motorized",) * 3, ("artillery_battalion",)),
        support("armored_car_recon", "engineer"))
    experience = next(u.experience for u in units if cavalry(u))
    units = remove(units, "1st and 2nd Cavalry Brigade", cavalry)
    units += (PowerUnit(mobile.name, 11471, experience, 0.60, name="Mobile Division"),)
    templates = tuple(t for t in old.templates.values() if t.name != "Cavalry Division") + (mobile,)
    fleets = refit(
        old.fleets,
        leave="""HMS Centaur, HMS Concord, HMS Cambrian, HMS Canterbury, HMS Castor, HMS Constance, HMS Champion,
        HMS Comus, HMS X1, HMS L18, HMS L19, HMS L21, HMS L22, HMS L52, HMS L53, HMS L54, HMS L69, HMS L71, HMS H23,
        HMS H30, HMS Shakespeare, HMS Spenser, HMS Seafire, HMS Senator, HMS Serene, HMS Spindrift, HMS Sportive,
        HMS Swallow, HMS Trojan, HMS Trusty, HMS Turbulent, HMS Valkyrie, HMS Vectis, HMS Venturous, HMS Violent,
        HMS Abdiel, HMS Tetrarch, HMS Thisbe, HMS Sesame, HMS Sirdar, HMS Scotsman, HMS Seraph, HMS Steadfast,
        Destroyer Division 9, Destroyer Division 10""",
        join={
            "Home Fleet": (
                *ships("CL_1933", "Southampton, Newcastle, Sheffield, Glasgow, Aurora", "HMS "),
                *ships("DD_1933", "Exmouth, Echo, Eclipse, Electra, Encounter, Escapade, Escort, Esk, Express", "HMS "),
                *ships("DD_1933", "Faulknor, Fame, Fearless, Firedrake, Foresight, Forester, Fortune, Foxhound, Fury", "HMS "),
            ),
            "2nd Submarine Flotilla": (
                *ships("SS_1933", "Swordfish, Sturgeon, Seahorse, Starfish, Sealion, Shark, Snapper, Salmon, Seawolf", "HMS "),
                *ships("SS_1933", "Spearfish, Sunfish, Sterlet, Undine, Thames, Severn, Clyde", "HMS "),
            ),
            "Mediterranean Fleet": (
                *ships("BB_1912", "Barham", "HMS "),
                *ships("CL_1933", "Arethusa, Galatea, Penelope", "HMS "),
                *ships("DD_1933", "Grenville, Gallant, Garland, Gipsy, Glowworm, Grafton, Grenade, Greyhound, Griffin", "HMS "),
                *ships("DD_1933", "Hardy, Hasty, Havock, Hereward, Hero, Hostile, Hotspur, Hunter, Hyperion", "HMS "),
                *ships("DD_1933", "Inglefield, Icarus, Ilex, Imogen, Imperial, Impulsive, Intrepid, Isis, Ivanhoe", "HMS "),
                *ships("DD_1936", "Afridi, Cossack, Mohawk, Zulu", "HMS "),
            ),
            "1st Submarine Flotilla": ships("SS_1933", "Porpoise, Narwhal, Cachalot", "HMS "),
            "America & West Indies Station": ships("CL_1933", "Orion, Ajax, Apollo", "HMS "),
            "Africa Station": ships("CL_1933", "Neptune, Amphion", "HMS "),
            "East Indies Station": ships("CL_1933", "Manchester", "HMS "),
            "China Station": ships("CL_1933", "Birmingham", "HMS "),
            # Back from New Zealand since 1936, like Dunedin since 1937. The 1933 file has Dunedin here as well.
            "Reserve Fleet": ships("CL_1912", "Diomede", "HMS "),
            "4th Submarine Flotilla": (
                *ships("SS_1922", "Rainbow, Pandora", "HMS "), *ships("SS_1933", "Grampus, Rorqual", "HMS ")),
        },
    )
    return Power(
        "ENG", templates, units, fleets,
        wings=(
            (126, "Fighter_equipment_1933", 200), (125, "Fighter_equipment_1933", 100), (129, "Fighter_equipment_1933", 100),
            (127, "Fighter_equipment_1936", 100),
            (125, "Tactical_Bomber_equipment_1936", 200), (130, "Tactical_Bomber_equipment_1933", 200),
            (129, "Tactical_Bomber_equipment_1933", 50), (823, "Tactical_Bomber_equipment_1925", 36),
            (123, "Fighter_Bomber_equipment_1933", 150), (128, "Fighter_Bomber_equipment_1933", 100),
            (551, "Fighter_Bomber_equipment_1933", 36),
            (131, "Naval_Bomber_equipment_1925", 100), (127, "Naval_Bomber_equipment_1925", 80),
            (336, "Naval_Bomber_equipment_1925", 36), (116, "Naval_Bomber_equipment_1925", 12),
        ),
        stockpile={},
        # The rearmament of 1938 went to the air force first: 14 of 39 factories build aircraft.
        lines=(
            Line("Small_Arms_equipment_1935", 5), Line("Heavy_Weapons_equipment_1936", 2), Line("Support_equipment_1", 2),
            Line("Artillery_equipment_1935", 4), Line("Anti_Aircraft_Gun_equipment_1935", 4),
            Line("Anti_Tank_Gun_equipment_1935", 2), Line("Motorized_equipment_1932", 3),
            Line("Light_Tank_equipment_1936", 2), Line("Medium_Tank_equipment_1936", 1),
            Line("Fighter_equipment_1936", 6), Line("Tactical_Bomber_equipment_1936", 5),
            Line("Fighter_Bomber_equipment_1933", 1), Line("Naval_Bomber_equipment_1925", 2),
            Line("CV_equipment_1933", 3, built(date(1935, 9, 16), date(1938, 12, 16)), 1),  # Ark Royal
            Line("BB_equipment_1933", 3, built(date(1937, 1, 1), date(1940, 12, 11)), 1),  # King George V
            Line("BB_equipment_1933", 3, built(date(1937, 1, 1), date(1941, 3, 31)), 1),  # Prince of Wales
            Line("CL_equipment_1933", 5, 0.90, 2),  # Liverpool, Gloucester
            Line("DD_equipment_1936", 10, 0.80, 8),
        ),
        efficiency=50,
    )


def new_zealand() -> Power:
    """The file of 1933 with the squadron of 1938: Achilles relieved Diomede in March 1936, Leander Dunedin in 1937.

    Army, aircraft and production stay as they were, but have to be here: set_oob replaces the whole file.
    """
    old = read_old("NZL_1933")
    fleets = refit(
        old.fleets, leave="HMNZS Diomede, HMNZS Dunedin",
        # The same class as Leander, which the 1933 file gives this hull; the country cannot build the one of 1933.
        join={"New Zealand Division": ships("CL_1922", "Achilles", "HMNZS ")},
    )
    return Power("NZL", tuple(old.templates.values()), old.units, fleets,
                 wings=((284, "Fighter_Bomber_equipment_1933", 10),), stockpile={},
                 lines=(Line("Small_Arms_equipment_1900", 1, 0.59),), efficiency=100)


# ----------------------------------------------------------------------------------------------- France
def france() -> Power:
    old = read_old("FRA_1933")
    tank_infantry = "Division d'Infanterie avec Régiment de Chars de Combat"
    light = ("artillery_battalion_light",) * 2
    # An AI script builds its own locked templates when "Division d'Infanterie Motorisée" or "Division Légère
    # Mécanique" is missing, so these two need the year in their names.
    motorised = PowerTemplate(
        "Division d'Infanterie Motorisée 1938", "FRA_MOT_01",
        columns(("motorized",) * 5, ("motorized",) * 4, (*light, "artillery_battalion")),
        old.templates[tank_infantry].support)
    mechanised = PowerTemplate(
        "Division Légère Mécanique 1938", "FRA_LMEC_01",
        columns(("light_armor",) * 4, ("armored_car_battalion",), ("motorized",) * 3, light),
        old.templates["Division de Cavalerie"].support)
    units = without_reserves(old.units, "FRA")
    # The seven infantry divisions with tanks in the 1933 file carry the numbers of the seven motorised ones.
    units = change(units, "infantry divisions with tanks", of(tank_infantry), template=motorised.name)
    # In fact the 4th Cavalry Division stayed on until the light mechanised divisions were ready; two are replaced here.
    units = change(units, "4th Cavalry Division", of("Division de Cavalerie", 4), template=mechanised.name, number=1)
    units = change(units, "5th Cavalry Division", of("Division de Cavalerie", 5), template=mechanised.name, number=2)
    home = {motorised.name, mechanised.name, "Division de Cavalerie", "Division d'Infanterie", "Division d'Infanterie Alpine",
            "Division d'Infanterie Nord-Africaine", "Division d'Infanterie Coloniale"}
    units = change(units, "divisions at home", lambda u: u.template in home, experience=0.12, equipment=0.75, variants=())
    templates = tuple(t for t in old.templates.values() if t.name != tank_infantry) + (motorised, mechanised)
    fleets = refit(
        old.fleets,
        leave="Diderot, Voltaire, Jean Bart, Condé, Gueydon, Metz, Thionville, Mulhouse",
        # Three boats each: the twelve of the La Melpomène class, in service from 1936 to 1938.
        newer={f"{n} Division de torpilleurs": "DD_equipment_1933" for n in (11, 12, 13, 14)},
        join={
            "Flotte de la Méditerranée": (
                *ships("CA_1933", "Algérie"), *ships("CL_1933", "La Galissonnière, Jean de Vienne, La Marseillaise"),
                *ships("DD_1933", "5 Division de contre-torpilleurs, 9 Division de contre-torpilleurs")),
            "Flotte de l'Atlantique": (
                *ships("BC_1933", "Dunkerque"), *ships("CL_1933", "Émile Bertin, Gloire, Montcalm, Georges Leygues"),
                *ships("DD_1933", "8 Division de contre-torpilleurs, 10 Division de contre-torpilleurs")),
            "II Région navale": (
                *ships("SS_1922", "Surcouf"), *ships("SS_1933", "8 Division de sous-marins, 16 Division de sous-marins")),
            "III Région navale": ships("SS_1933", "15 Division de sous-marins"),
        },
    )
    return Power(
        "FRA", templates, units, fleets,
        wings=(
            (28, "Fighter_equipment_1933", 150), (18, "Fighter_equipment_1933", 150), (16, "Fighter_equipment_1933", 100),
            (18, "Tactical_Bomber_equipment_1933", 200), (762, "Tactical_Bomber_equipment_1933", 100),
            (21, "Tactical_Bomber_equipment_1933", 50), (14, "Naval_Bomber_equipment_1925", 60),
            (21, "Naval_Bomber_equipment_1925", 40), (459, "Fighter_Bomber_equipment_1933", 50),
        ),
        # The light tanks stand for the tank regiments the infantry divisions had in the 1933 file.
        stockpile={"Super_Heavy_Tank_equipment_1917": 10, "Medium_Tank_equipment_1926": 100, "Light_Tank_equipment_1936": 300},
        lines=(
            Line("Small_Arms_equipment_1935", 5), Line("Heavy_Weapons_equipment_1936", 2), Line("Support_equipment_1", 3),
            Line("Artillery_equipment_1935", 5), Line("Anti_Tank_Gun_equipment_1935", 2),
            Line("Anti_Aircraft_Gun_equipment_1935", 2), Line("Motorized_equipment_1932", 3),
            Line("Light_Tank_equipment_1936", 2), Line("Medium_Tank_equipment_1936", 2),
            Line("Armored_Car_equipment_1936", 1), Line("Fighter_equipment_1936", 3),
            Line("Tactical_Bomber_equipment_1936", 2),
            Line("BC_equipment_1933", 2, built(date(1934, 11, 25), date(1939, 4, 6)), 1),  # Strasbourg
            Line("BB_equipment_1933", 3, built(date(1935, 10, 22), date(1940, 7, 15)), 1),  # Richelieu
            Line("BB_equipment_1933", 2, 0.25, 1),  # Jean Bart, put to sea unfinished in June 1940
            Line("DD_equipment_1933", 5, 0.70, 3),
        ),
        efficiency=50,
    )


# ------------------------------------------------------------------------------------------------ Italy
RED_SEA_FLEET = "Comando Navale Africa Orientale Italiana"
COLONIAL_CORPS = "Corpo di Truppe Coloniali"
EAST_AFRICAN_PROVINCES = (12766, 12991)  # Asmara, Mogadishu


def italy() -> Power:
    old = read_old("ITA_1933")
    alpine = replace(old.templates["Brigata Alpina"], name="Divisione Alpina 1935", group="ITA_MTN_01")
    # These three are defined in files no script loads any more.
    armoured = read_template("ITA_Pariani", "Brigata Celere Corazzata")
    motorised = read_template("ITA_Motorized", "Divisione Motorizzata")
    libyan = read_template("ITA_Libyan_Infantry", "Divisione Coloniale")
    units = remove(old.units, "colonial corps in East Africa",
                   lambda u: u.template == COLONIAL_CORPS and u.location in EAST_AFRICAN_PROVINCES)
    units = change(units, "alpine brigades", of("Brigata Alpina"), template=alpine.name)
    units += tuple(PowerUnit(template, province, 0, 0, number) for template, number, province in (
        ("Divisione Celere", 3, 3780), (alpine.name, 5, 11598),
        (armoured.name, 1, 6946), (armoured.name, 2, 3604), (motorised.name, 101, 6790), (motorised.name, 102, 3604)))
    units += read_units("ITA_Libyan_Infantry")
    units = tuple(replace(u, experience=0.12, equipment=0.65) for u in units)
    templates = tuple(
        # Provincial names such as "Divisione Militare Territoriale di Torino" ended in 1934.
        replace(t, group="ITA_INF_01") if t.group == "ITA_DMT_01" else t
        for t in old.templates.values() if t.name != "Brigata Alpina") + (alpine, armoured, motorised, libyan)
    fleets = refit(
        tuple(f for f in old.fleets if f.name != RED_SEA_FLEET),
        # Andrea Doria and Caio Duilio lay in the yards for their rebuilding and are in the production lines.
        leave="RN Pisa, RN Ancona, RN Campania, RN Libia, RN Quarto, X2, X3, H3, RN Andrea Doria, RN Caio Duilio",
        # These are boats of the Spica class of 1937 and 1938; only the 1933 file has them too early.
        newer=dict.fromkeys(("Lupo", "Lince", "Lira", "Libra", "Cigno", "Castore", "Climene", "Centauro"), "DD_equipment_1933"),
        join={
            "Prima Squadra": (
                *ships("CL_1933", "Raimondo Montecuccoli, Muzio Attendolo, Emanuele Filiberto Duca d'Aosta, "
                       "Eugenio di Savoia, Luigi di Savoia Duca degli Abruzzi, Giuseppe Garibaldi", "RN "),
                *ships("DD_1933", "Alfieri, Carducci, Gioberti, Oriani, Camicia Nera, Aviere")),
            "Seconda Squadra": (
                *ships("CA_1922", "Bolzano", "RN "), *ships("CL_1922", "Luigi Cadorna, Armando Diaz", "RN "),
                *ships("DD_1933", "Maestrale, Grecale, Libeccio, Scirocco")),
            "Comando Militare Marittimo Sicilia": ships("DD_1933", "Spica, Sirio, Sagittario, Perseo, Vega, Alcione"),
            "Comando Militare Marittimo Sardegna": ships("DD_1933", "Aldebaran, Altair, Antares, Andromeda"),
            "1o Squadrone di sommergibili": (
                *ships("SS_1922", "Argonauta, Fisalia, Medusa, Salpa, Serpente, Jalea, Jantina"),
                *ships("SS_1933", "Glauco, Otaria, Calvi, Finzi, Tazzoli"),
                *ships("SS_1936", "Perla, Gemma, Berillo, Diaspro")),
            "3o Squadrone di sommergibili": (
                *ships("SS_1922", "Bragadin, Corsi, Fieramosca, Settembrini, Settimo"),
                *ships("SS_1933", "Sirena, Naiade, Nereide, Anfitrite, Galatea, Ondina"),
                *ships("SS_1936", "Turchese, Corallo, Ambra, Onice, Iride, Malachite")),
            "4o Squadrone di sommergibili": (
                *ships("SS_1922", "Squalo, Narvalo, Delfino, Tricheco"),
                *ships("SS_1933", "Diamante, Smeraldo, Rubino, Topazio, Ametista, Zaffiro"),
                *ships("SS_1936", "Adua, Axum, Aradam, Alagi")),
        },
    )
    return Power(
        "ITA", templates, units, fleets,
        wings=(
            (159, "Fighter_equipment_1933", 200), (2, "Fighter_equipment_1933", 80), (115, "Fighter_equipment_1933", 100),
            (449, "Fighter_equipment_1933", 20), (160, "Tactical_Bomber_equipment_1933", 110),
            (448, "Tactical_Bomber_equipment_1933", 50), (858, "Tactical_Bomber_equipment_1936", 100),
            (115, "Tactical_Bomber_equipment_1936", 100), (158, "Fighter_Bomber_equipment_1933", 150),
            (114, "Naval_Bomber_equipment_1925", 80), (115, "Naval_Bomber_equipment_1925", 50),
        ),
        stockpile={"Light_Tank_equipment_1926": 200},
        lines=(
            Line("Small_Arms_equipment_1935", 5), Line("Heavy_Weapons_equipment_1936", 2), Line("Support_equipment_1", 3),
            Line("Artillery_equipment_1935", 5), Line("Anti_Tank_Gun_equipment_1935", 2),
            Line("Anti_Aircraft_Gun_equipment_1935", 3), Line("Motorized_equipment_1932", 2),
            Line("Light_Tank_equipment_1934", 2), Line("Fighter_equipment_1933", 3),
            Line("Tactical_Bomber_equipment_1936", 3),
            Line("BB_equipment_1933", 4, built(date(1934, 10, 28), date(1940, 5, 6)), 2),  # Littorio, Vittorio Veneto
            Line("BB_equipment_1906", 3, 0.60, 2),  # Andrea Doria, Caio Duilio
            Line("DD_equipment_1933", 5, 0.70, 6),
        ),
        efficiency=50,
    )


def italian_east_africa() -> Power:
    """The colony has forces of its own because the building checks accept no Italian troops on a subject's soil."""
    italian = read_old("ITA_1933")
    corps = replace(italian.templates[COLONIAL_CORPS], group=None)
    colonial = replace(read_template("ITA_Colonial_Troops_Ethiopia", "Divisione Fanteria Coloniale"), locked=False)
    infantry = replace(italian.templates["Divisione Fanteria"], group=None)
    units = tuple(replace(u, experience=0.12, equipment=0.65) for u in italian.units
                  if u.template == COLONIAL_CORPS and u.location in EAST_AFRICAN_PROVINCES)
    hot = units[0].extra
    units += (
        # Colonial battalions were kept per governorate; the two names say that and are no historical division names.
        PowerUnit(colonial.name, 1984, 0.12, 0.65, name="Truppe Coloniali del Governo dell'Amara", extra=hot),
        PowerUnit(colonial.name, 12714, 0.12, 0.65, name="Truppe Coloniali del Governo dell'Harar", extra=hot),
        PowerUnit(infantry.name, 13520, 0.12, 0.65, name='65ª Divisione Fanteria \\"Granatieri di Savoia\\"', extra=hot),
    )
    return Power(
        "AOI", (corps, colonial, infantry), units, tuple(f for f in italian.fleets if f.name == RED_SEA_FLEET),
        wings=((550, "Tactical_Bomber_equipment_1933", 40), (550, "Fighter_equipment_1933", 20)),  # part of Italy's 1,100
        stockpile={}, lines=(), efficiency=50, equipment_owner="ITA",
    )


# ---------------------------------------------------------------------------------------- Soviet Union
RIFLE, MOUNTAIN, CAVALRY = "Strelkovaya Diviziya", "Gornostrelkovaya Diviziya", "Kavaleriyskaya Diviziya"
MOUNTAIN_CAVALRY, SECURITY = "Gornokavaleriyskaya Diviziya", "Diviziya Osobogo Naznacheniya"
TANK_CORPS, TANK_BRIGADE, HEAVY_BRIGADE = "Tankovyy Korpus", "Tankovaya Brigada", "Tyazhelaya Tankovaya Brigada"
# Kiev and Belorussian military districts, then the Far East and Transbaikalia: they were kept at a higher strength.
SOVIET_READY = {
    9481, 11464, 6480, 3457, 3511, 11477, 6593, 11490, 11514, 504, 9451, 9576,
    331, 11370, 360, 6326, 11241, 9288, 6233, 306,
    957, 3787, 3977, 6838, 11643, 7763, 1672, 11879, 7786, 4719, 4677,
}
# The garrisons of the added divisions and tank units are a reconstruction. The 105th was raised in the Maritime
# Province in 1936.
SOVIET_NEW_RIFLES = {11: 3120, 45: 11514, 52: 331, 58: 9451, 70: 3151, 87: 504, 90: 11202, 92: 3787, 93: 1672, 97: 3457,
                     105: 11643}
# SOV_ARMC_02 counts the corps by itself: 1 is the 20th, 2 the 25th, 3 the 10th and 4 the 15th.
SOVIET_TANK_CORPS = {3: 3120, 4: 11370, 1: 1672, 2: 11464}
# Nine units for the 28 separate tank brigades of 1938, named after the military districts.
SOVIET_TANK_BRIGADES = {
    3151: "Tankovye Brigady Leningradskogo VO", 360: "Tankovye Brigady Belorusskogo VO (Slutsk)",
    9288: "Tankovye Brigady Belorusskogo VO (Gomel)", 11477: "Tankovye Brigady Kievskogo VO (Zhitomir)",
    504: "Tankovye Brigady Kievskogo VO (Belaya Tserkov)", 418: "Tankovye Brigady Kharkovskogo VO",
    1672: "Tankovye Brigady Zabaykalskogo VO", 957: "Tankovye Brigady Dalnego Vostoka",
}
MOSCOW = 6380


def soviet_union() -> Power:
    old = read_old("SOV_1933")
    # Lists of the time after the reform of the army: the focus that opens them is finished in 1938.
    groups = {"SOV_INF_01": "SOV_INF_39", "SOV_MTN_01": "SOV_MTN_39", "SOV_CAV_01": "SOV_CAV_39"}
    dropped = {"Strelkovaya Brigada", "Kavaleriyskaya Brigada", "Mekhanizirovannyy Korpus"}
    templates = tuple(replace(t, group=groups.get(t.group or "", t.group))
                      for t in old.templates.values() if t.name not in dropped)
    templates += (
        PowerTemplate(TANK_CORPS, "SOV_ARMC_02", columns(("light_armor",) * 5, ("light_armor",) * 4, ("motorized",) * 3),
                      old.templates["Mekhanizirovannyy Korpus"].support),
        PowerTemplate(TANK_BRIGADE, None, columns(("light_armor",) * 5, ("motorized",)), support("engineer")),
        PowerTemplate(HEAVY_BRIGADE, None, columns(("medium_armor",) * 3), support("engineer")),
    )
    units = remove(old.units, "mechanised corps", of("Mekhanizirovannyy Korpus"))
    # The Murmansk brigade became the 54th Mountain Rifle Division in 1936.
    units = change(units, "Murmansk brigade", of("Strelkovaya Brigada", 54), template=MOUNTAIN)
    units = change(units, "rifle divisions that are mountain divisions by 1938", of(RIFLE, 20, 63, 68, 96), template=MOUNTAIN)
    units = change(units, "cavalry brigades", of("Kavaleriyskaya Brigada", 16, 36), template=CAVALRY)
    units = change(units, "Caucasian cavalry brigade", of("Kavaleriyskaya Brigada", 17), template=MOUNTAIN_CAVALRY)
    units += tuple(PowerUnit(RIFLE, p, 0, 0, n) for n, p in SOVIET_NEW_RIFLES.items())
    units += tuple(PowerUnit(TANK_CORPS, p, 0, 0, n) for n, p in SOVIET_TANK_CORPS.items())
    units += tuple(PowerUnit(TANK_BRIGADE, p, 0, 0, name=name) for p, name in SOVIET_TANK_BRIGADES.items())
    units += (PowerUnit(HEAVY_BRIGADE, MOSCOW, 0, 0, name="Tyazhelye Tankovye Brigady (Moskva)"),)
    units = tuple(
        # The OGPU became part of the NKVD in 1934.
        replace(u, name="Diviziya Osobogo Naznacheniya NKVD SSSR imeni F. E. Dzerzhinskogo") if u.template == SECURITY
        else replace(u, experience=0.05, equipment=0.50 if u.location in SOVIET_READY else 0.35, variants=())
        for u in units)
    fleets = refit(
        old.fleets, leave="Frunze",
        join={
            "Krasnoznamenny Baltiisky Flot": (
                # Rebuilt from 1931 to 1934. Gremyashchiy is missing on purpose: she entered service in August 1939.
                *ships("BB_1900", "Oktyabrskaya Revolutsiya"), *ships("CA_1933", "Kirov"), *ships("DD_1933", "Leningrad"),
                *ships("SS_1933", ", ".join(f"Shch-{n}" for n in range(301, 312)))),
            "Chernomorskiy Flot": (
                *ships("DD_1933", "Moskva"), *ships("SS_1933", ", ".join(f"Shch-{n}" for n in range(201, 211)))),
            "Tikhookeanskiy Flot": ships("SS_1933", ", ".join(f"Shch-{n}" for n in range(109, 125))),
        },
    )
    return Power(
        "SOV", templates, units, fleets,
        wings=(
            *((state, "Fighter_equipment_1936", 200) for state in (219, 195, 202, 206)),
            (408, "Fighter_equipment_1933", 150), (563, "Fighter_equipment_1933", 100), (192, "Fighter_equipment_1933", 100),
            (193, "Tactical_Bomber_equipment_1936", 200), (207, "Tactical_Bomber_equipment_1936", 200),
            (195, "Tactical_Bomber_equipment_1936", 100), (409, "Tactical_Bomber_equipment_1936", 150),
            (222, "Strategic_Bomber_equipment_1933", 100), (408, "Strategic_Bomber_equipment_1933", 70),
            (206, "Fighter_Bomber_equipment_1924", 150), (221, "Fighter_Bomber_equipment_1924", 150),
            (218, "Fighter_Bomber_equipment_1924", 80), (563, "Fighter_Bomber_equipment_1924", 70),
            (137, "Naval_Bomber_equipment_1925", 80),
        ),
        stockpile={"Motorized_equipment_1916": 1600, "Light_Tank_equipment_1934": 600},
        lines=(
            Line("Small_Arms_equipment_1935", 14), Line("Heavy_Weapons_equipment_1936", 5), Line("Support_equipment_1", 6),
            Line("Artillery_equipment_1935", 11), Line("Anti_Tank_Gun_equipment_1935", 4),
            Line("Anti_Aircraft_Gun_equipment_1935", 4), Line("Motorized_equipment_1932", 6),
            Line("Light_Tank_equipment_1936", 6), Line("Medium_Tank_equipment_1936", 1),
            Line("Fighter_equipment_1936", 6), Line("Tactical_Bomber_equipment_1936", 5),
            Line("DD_equipment_1933", 2, 0.85, 10), Line("SS_equipment_1933", 2, 0.60, 10),
            Line("CA_equipment_1933", 1, 0.80, 1),  # Voroshilov
        ),
        efficiency=50,
    )


# ---------------------------------------------------------------------------------------- United States
def united_states() -> Power:
    old = read_old("USA_1933")
    # The marines left Haiti in August 1934.
    units = change(old.units, "marines in Haiti", of("Marines", 1), location=788)
    fleets = refit(
        old.fleets, leave="USS Langley",
        join={
            "Aircraft, Battle Force": ships("CV_1930", "Ranger", "USS "),
            "Cruisers, Battle Force": (
                *ships("CA_1933", "New Orleans, Astoria, Minneapolis, San Francisco", "USS "),
                *ships("CL_1933", "Boise, Honolulu", "USS ")),
            "Destroyer Flotilla 1": ships(
                "DD_1933", "Farragut, Dewey, Hull, MacDonough, Worden, Dale, Monaghan, Aylwin, Porter, Selfridge, McDougal, "
                "Winslow, Phelps, Clark, Moffett, Balch", "USS "),
            "Destroyer Flotilla 2": ships(
                "DD_1933", "Mahan, Cummings, Drayton, Lamson, Flusser, Reid, Case, Conyngham, Cassin, Shaw, Tucker, Downes, "
                "Cushing, Perkins, Smith, Preston, Dunlap, Fanning", "USS "),
            "Scouting Force": (
                *ships("CV_1933", "Yorktown, Enterprise", "USS "), *ships("CA_1933", "Tuscaloosa, Quincy, Vincennes", "USS "),
                *ships("CL_1933", "Brooklyn, Philadelphia, Savannah, Nashville", "USS "),
                *ships("DD_1936", "Gridley, Craven, McCall, Maury, Bagley, Blue, Helm, Mugford, Ralph Talbot, Henley, "
                       "Patterson, Jarvis, Somers, Warrington, Sampson", "USS ")),
            "Submarine Squadron 6": ships(
                "SS_1933", "Porpoise, Pike, Shark, Tarpon, Perch, Pickerel, Permit, Plunger, Pollack, Pompano", "USS "),
            "Submarine Squadron 4": ships("SS_1936", "Salmon, Seal, Skipjack, Snapper, Stingray, Sturgeon", "USS "),
        },
    )
    return Power(
        "USA", tuple(old.templates.values()), units, fleets,
        wings=(
            (362, "Fighter_equipment_1933", 100), (393, "Fighter_equipment_1933", 90), (393, "Fighter_equipment_1936", 30),
            (1052, "Fighter_equipment_1933", 60), (629, "Fighter_equipment_1933", 60), (685, "Fighter_equipment_1933", 40),
            (362, "Tactical_Bomber_equipment_1933", 120), (1052, "Tactical_Bomber_equipment_1933", 100),
            (629, "Tactical_Bomber_equipment_1925", 60), (685, "Tactical_Bomber_equipment_1925", 30),
            (371, "Fighter_Bomber_equipment_1933", 100), (1052, "Fighter_Bomber_equipment_1933", 60),
            (362, "Naval_Bomber_equipment_1925", 100), (385, "Naval_Bomber_equipment_1925", 100),
        ),
        stockpile={"Light_Tank_equipment_1917": 818, "Heavy_Tank_equipment_1917": 60},
        lines=(
            Line("Small_Arms_equipment_1935", 4), Line("Heavy_Weapons_equipment_1936", 1), Line("Support_equipment_1", 3),
            Line("Artillery_equipment_1935", 3), Line("Anti_Tank_Gun_equipment_1935", 1),
            Line("Anti_Aircraft_Gun_equipment_1935", 2), Line("Motorized_equipment_1932", 3),
            Line("Light_Tank_equipment_1936", 2), Line("Fighter_equipment_1936", 3),
            Line("Tactical_Bomber_equipment_1936", 3),
            Line("CV_equipment_1933", 3, built(date(1936, 4, 1), date(1940, 4, 25)), 1),  # Wasp
            Line("CA_equipment_1933", 3, built(date(1935, 10, 28), date(1939, 2, 16)), 1),  # Wichita
            Line("CL_equipment_1933", 6, 0.90, 3),  # Phoenix, St. Louis, Helena
            Line("DD_equipment_1936", 10, 0.60, 10), Line("SS_equipment_1936", 6, 0.70, 6),
        ),
        efficiency=50,
    )


# ------------------------------------------------------------------------------------- smaller countries
def hungary() -> Power:
    old = read_old("HUN_1933")
    motorised = PowerTemplate("Gépkocsizó dandár", "HUN_MOT_02", columns(
        ("motorized",) * 4, ("light_armor",), ("artillery_battalion_light",)), support("signal_company", "engineer"))
    units = old.units + (PowerUnit(motorised.name, 9660, 0.18, 0, 1),)
    return Power(
        "HUN", (*old.templates.values(), motorised), tuple(replace(u, equipment=0.50) for u in units), (),
        wings=((43, "Fighter_equipment_1933", 60), (43, "Tactical_Bomber_equipment_1936", 30)),
        stockpile={},
        lines=(
            Line("Small_Arms_equipment_1935", 3), Line("Support_equipment_1", 1), Line("Artillery_equipment_1935", 2),
            Line("Anti_Aircraft_Gun_equipment_1935", 1), Line("Anti_Tank_Gun_equipment_1935", 1),
            Line("Light_Tank_equipment_1934", 1), Line("Fighter_equipment_1933", 1),
        ),
        efficiency=100,
    )


# La Paz twice, Cochabamba, Santa Cruz and Oruro. In 1933 all of them stand in the Chaco, which is Paraguayan now.
BOLIVIAN_GARRISONS = {1: 5230, 2: 5230, 3: 14893, 4: 14888, 5: 5229}
SIAMESE_GARRISONS = {1: 7408, 2: 7408, 3: 12264, 4: 1488, 5: 7236}  # Bangkok twice, Korat, Chiang Mai, Hat Yai


def bolivia() -> Power:
    old = read_old("BOL_1933")
    units = remove(old.units, "divisions disbanded after the Chaco War", lambda u: u.number not in BOLIVIAN_GARRISONS)
    units = tuple(replace(u, location=BOLIVIAN_GARRISONS[u.number]) for u in units)
    return Power("BOL", tuple(old.templates.values()), units, (), wings=(), stockpile={},
                 lines=(Line("Small_Arms_equipment_1916", 1),), efficiency=100)


def siam() -> Power:
    old = read_old("SIA_1933")
    template = next(iter(old.templates))
    # The name list has no fifth division, and this is how it writes the others.
    units = tuple(PowerUnit(template, p, 0.10, 0.50, n if n != 5 else None, "Kxngphl Thhār Rāb Thī 5" if n == 5 else None)
                  for n, p in SIAMESE_GARRISONS.items())
    fleets = refit(old.fleets, join={"Kxngthaph reux thiy": ships("CA_1906", "Sri Ayudhya, Thonburi", "HTMS ")})
    return Power(
        "SIA", tuple(old.templates.values()), units, fleets,
        wings=((289, "Fighter_equipment_1924", 40), (289, "Tactical_Bomber_equipment_1925", 20)),
        stockpile={"Small_Arms_equipment_1916": 1000, "Artillery_equipment_1910": 20, "Support_equipment_1": 60},
        lines=(Line("Small_Arms_equipment_1916", 1),), efficiency=100)


def forces() -> dict[str, Power]:
    return {f.tag: f for f in (britain(), new_zealand(), france(), italy(), soviet_union(), united_states(), hungary(), bolivia(), siam(),
                               italian_east_africa())}


# ------------------------------------------------------------------------------------------- technologies
SERVICES_1933 = """
Recon_1933 Signal_Company_1933 Logistics_Company_1933 Maintenance_Company_1933 Field_Hospital_Health_1933
Field_Hospital_Psychology_1933 Military_Police_1933 Weather_Company_Desert_1933 Weather_Company_Snow_1933
DHGE_Div_HQ_Foot_1934"""
SERVICES_1936 = """
Recon_1936 Signal_Company_1936 Logistics_Company_1936 Maintenance_Company_1936 Field_Hospital_Health_1936
Field_Hospital_Psychology_1936"""
ARMS = "Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936 Artillery_1935 Anti_Aircraft_Gun_1935 Anti_Tank_Gun_1935"
INDUSTRY = "Factory_Controllers Mineral_Discovery Oil_Distillation DHGE_Industrial_Metallurgy_1934"
MASS_PRODUCTION = "Assembly_Lines Basic_Oil_Refining"
RADIO = "Teleprinter Radio_Broadcasting DHGE_Shortwave_Radio_1934"
AIRCRAFT = """
DHGE_All_Metal_Monoplane_1934 Fighter_1933 Fighter_Bomber_1933 Tactical_Bomber_1933 Fighter_1936 Tactical_Bomber_1936"""
GREAT_POWER = (SERVICES_1933, ARMS, INDUSTRY, AIRCRAFT)
# A technology the country has in 1933 already is taken out again: naming it twice would hide a mistake.
KNOWN_IN_1933 = {
    "ENG": {"Fighter_Bomber_1933", "Teleprinter"},
    "FRA": {"Anti_Tank_Gun_1935", "Fighter_1933", "Tactical_Bomber_1933", "Teleprinter"},
    "USA": {"Fighter_1933", "Teleprinter"},
}
TECHNOLOGIES = {
    "ENG": (*GREAT_POWER, SERVICES_1936, MASS_PRODUCTION, RADIO, """
        Blockhouses Demolition_Team Pontoon_Bridges Pioneers Light_Tank_1934 Light_Tank_1936 Armored_Car_1936
        Medium_Tank_1936 Strategic_Bomber_1933 CV_Fighter_1933 CL_1933 SS_1933 CA_1933 CV_1933 BB_1933 DD_1936
        Decimetric_Radar DHGE_Early_Air_Warning_1938"""),
    "FRA": (*GREAT_POWER, SERVICES_1936, MASS_PRODUCTION, RADIO, """
        Blockhouses Demolition_Team Pontoon_Bridges Pioneers Light_Tank_1934 Light_Tank_1936 Armored_Car_1936
        Medium_Tank_1936 CA_1933 BB_1933"""),
    "ITA": (*GREAT_POWER, RADIO, """
        Optical_Sighting_Mechanism Motorized_1932 Light_Tank_1934 DD_1933 CL_1933 CA_1933 SS_1933 SS_1936 BB_1933"""),
    "SOV": (*GREAT_POWER, MASS_PRODUCTION, RADIO, """
        Weather_Company_Desert_1916 Blockhouses Demolition_Team Pontoon_Bridges Motorized_1932 Light_Tank_1934
        Light_Tank_1936 Medium_Tank_1936 Strategic_Bomber_1933 DD_1933 CL_1933 CA_1933 Ski_Training
        Airborne_Training_School"""),
    "USA": (*GREAT_POWER, MASS_PRODUCTION, RADIO, """
        Weather_Company_Desert_1916 Motorized_1932 Light_Tank_1934 Light_Tank_1936 Strategic_Bomber_1933
        CV_Fighter_1933 CL_1933 CV_1933 SS_1933 SS_1936 DD_1936"""),
    "HUN": (*GREAT_POWER, """
        Split_Trail_Carriage Motor_Compatible_Carriage Optical_Sighting_Mechanism Weather_Company_1900
        Weather_Company_Desert_1916 Weather_Company_Snow_1916 Motorized_1932 Light_Tank_1934"""),
    "SIA": ("""
        Support_Company Field_Hospital_1900 Signal_Company_1914 Motorized_1916 Fighter_1924 Tactical_Bomber_1925
        CA_1885 CA_1895 CA_1906""",),
    # In 1933 the colony knows rifles only; without these its guns, trucks and support companies would stay empty.
    "AOI": ("""
        Support_Company Engineers Recon_1900 Field_Hospital_1900 Logistics_Company_1900 Industrial_Management
        Armored_Car_1911 Motorized_1916 Artillery_1910 Anti_Aircraft_Gun_1914 Artillery_1916 High_Explosive_Shells
        Split_Trail_Carriage Motor_Compatible_Carriage Optical_Sighting_Mechanism Anti_Tank_Gun_1935""",),
}
# France keeps its economy law: another one would move the stability start1938_countries.py is balanced for.
LAWS = {
    "ENG": ("law_early_mobilisation",),
    "ITA": ("two_year_service", "law_partial_mobilisation"),
    "SOV": ("law_partial_mobilisation",),
    "HUN": ("one_year_service", "law_early_mobilisation"),
}


def technologies(tag: str) -> list[str]:
    known = KNOWN_IN_1933.get(tag, set())
    return [name for part in TECHNOLOGIES.get(tag, ()) for name in part.split() if name not in known]


def bodies() -> dict[str, list[str]]:
    """Country tag -> lines for its 1938 history block, to stand after the lines of start1938_countries.py."""
    out = {tag: oob._block("set_technology", [f"{name} = 1" for name in technologies(tag)]) for tag in TECHNOLOGIES}
    for tag, laws in LAWS.items():
        out[tag] += oob._block("add_ideas", list(laws))
    return out


# --------------------------------------------------------------------------------------------- factories
FACTORY_TOTALS = {
    "ENG": (54, 39, 26), "FRA": (62, 32, 12), "ITA": (30, 30, 12), "SOV": (65, 68, 5), "USA": (195, 25, 28),
    "HUN": (15, 10, 0),
}
# state -> (civilian, military, dockyards). A state that is not named loses its factories.
FACTORIES: dict[str, dict[int, tuple[int, int, int]]] = {
    "ENG": {
        119: (2, 1, 3), 120: (1, 0, 0), 121: (3, 3, 6), 122: (2, 2, 0), 123: (2, 3, 2), 125: (3, 2, 1), 126: (10, 5, 0),
        127: (4, 3, 3), 128: (4, 6, 0), 129: (3, 4, 0), 130: (6, 5, 0), 131: (1, 1, 5), 132: (5, 4, 4), 136: (1, 0, 2),
        336: (1, 0, 0), 422: (1, 0, 0), 547: (1, 0, 0), 551: (1, 0, 0), 558: (1, 0, 0), 773: (1, 0, 0), 823: (1, 0, 0),
    },
    "FRA": {
        1: (1, 0, 0), 14: (2, 3, 5), 15: (1, 2, 1), 16: (3, 4, 0), 17: (2, 1, 0), 18: (3, 0, 0), 19: (0, 2, 2),
        20: (2, 2, 0), 21: (1, 0, 2), 23: (1, 0, 0), 24: (1, 0, 0), 25: (1, 0, 0), 26: (1, 1, 0), 27: (1, 1, 0),
        28: (2, 0, 0), 29: (2, 2, 0), 30: (1, 0, 0), 31: (2, 3, 0), 33: (0, 3, 0), 515: (1, 0, 0), 553: (1, 0, 0),
        762: (5, 1, 0), 763: (2, 0, 0), 790: (1, 0, 0), 1021: (2, 0, 0), 1022: (1, 0, 0), 1023: (1, 0, 0),
        1024: (1, 0, 0), 1025: (1, 0, 0), 1026: (3, 0, 1), 1027: (6, 4, 0), 1029: (4, 1, 0), 1030: (3, 2, 1),
        1169: (3, 0, 0),
    },
    "ITA": {
        2: (4, 2, 0), 39: (1, 0, 0), 114: (1, 0, 0), 115: (1, 0, 1), 117: (3, 2, 1), 156: (0, 0, 1), 157: (0, 1, 0),
        158: (1, 6, 0), 159: (3, 7, 0), 160: (4, 3, 2), 161: (2, 0, 1), 162: (3, 3, 0), 736: (1, 0, 0), 769: (1, 0, 0),
        856: (1, 2, 3), 857: (1, 2, 0), 858: (0, 0, 3), 957: (0, 1, 0), 1424: (2, 0, 0), 1425: (1, 1, 0),
    },
    "SOV": {
        40: (1, 0, 0), 137: (0, 0, 1), 192: (2, 1, 0), 195: (3, 6, 2), 197: (0, 0, 1), 199: (1, 0, 0), 202: (2, 3, 0),
        206: (2, 1, 0), 214: (1, 0, 0), 217: (2, 4, 0), 218: (2, 2, 0), 219: (6, 8, 0), 221: (2, 5, 0), 223: (0, 3, 0),
        226: (3, 2, 0), 229: (2, 0, 0), 230: (1, 1, 0), 231: (1, 0, 0), 234: (1, 0, 0), 239: (2, 0, 0), 242: (1, 1, 0),
        248: (3, 0, 0), 249: (1, 2, 0), 250: (1, 0, 0), 251: (1, 2, 0), 252: (2, 5, 0), 260: (1, 2, 0), 398: (0, 2, 0),
        405: (2, 2, 0), 408: (0, 0, 1), 409: (1, 1, 0), 561: (0, 1, 0), 566: (0, 2, 0), 569: (3, 1, 0), 570: (2, 2, 0),
        571: (1, 1, 0), 572: (2, 3, 0), 586: (3, 0, 0), 589: (1, 0, 0), 651: (2, 0, 0), 653: (2, 5, 0), 1251: (1, 0, 0),
        1462: (1, 0, 0),
    },
    "USA": {
        261: (8, 3, 0), 357: (3, 1, 3), 358: (7, 2, 4), 359: (7, 1, 0), 360: (7, 2, 4), 361: (3, 1, 1), 362: (2, 0, 5),
        363: (3, 0, 0), 364: (3, 0, 0), 365: (3, 0, 0), 366: (4, 0, 0), 367: (4, 0, 0), 368: (5, 0, 0), 369: (2, 1, 0),
        370: (1, 0, 0), 371: (3, 0, 1), 372: (2, 0, 0), 373: (5, 0, 0), 374: (3, 0, 0), 375: (5, 0, 0), 376: (2, 0, 0),
        377: (2, 0, 0), 378: (5, 0, 0), 382: (1, 0, 0), 383: (4, 0, 0), 384: (1, 0, 0), 385: (2, 0, 0), 386: (3, 1, 2),
        387: (2, 0, 0), 388: (1, 0, 0), 391: (6, 0, 0), 392: (4, 0, 0), 393: (8, 2, 0), 394: (6, 0, 0), 395: (13, 0, 0),
        396: (6, 0, 0), 686: (1, 0, 0), 777: (1, 0, 0), 778: (0, 1, 0), 779: (3, 0, 1), 780: (3, 0, 0), 781: (1, 0, 0),
        782: (1, 2, 1), 783: (2, 0, 0), 784: (1, 0, 0), 1052: (3, 0, 2), 1111: (7, 3, 0), 1332: (1, 0, 0),
        1485: (2, 1, 0), 1512: (1, 0, 0), 1513: (3, 0, 0), 1548: (1, 0, 0), 1549: (4, 0, 0), 1636: (3, 0, 2),
        1637: (4, 2, 2), 1680: (3, 0, 0), 1733: (4, 2, 0),
    },
    "HUN": {43: (4, 3, 0), 154: (4, 3, 0), 155: (4, 3, 0), 975: (2, 0, 0), 976: (1, 1, 0)},
}


# --------------------------------------------------------------------------------------------- rendering
def _with_extra(lines: list[str], extra: tuple[str, ...]) -> list[str]:
    return [*lines[:-1], *(f"\t{line}" for line in extra), lines[-1]]


def render(power: Power) -> str:
    owner = power.equipment_owner or power.tag
    lines = [f"# Generated by tools/build_1938_bookmark.py from tools/start1938_oob_powers.py: "
             f"{power.tag} on 28 September 1938."]
    for template in power.templates:
        lines += _with_extra(oob._render_template(template), getattr(template, "extra", ()))
    body: list[str] = []
    for unit in power.units:
        body += _with_extra(oob._render_unit(unit, power.tag), getattr(unit, "extra", ()))
    for fleet in power.fleets:
        body += oob._render_fleet(fleet, owner)
    lines += oob._block("units", body)
    if power.wings:
        lines += oob._render_wings(replace(power, tag=owner))
    if power.stockpile or power.lines:
        lines += oob._render_effects(power)
    return "\n".join(lines) + "\n"


# The 1933 file has 53 divisions on land that is Italian now. A country without a set_oob would load them.
ETHIOPIA = """# Generated by tools/build_1938_bookmark.py from tools/start1938_oob_powers.py: ETH on 28 September 1938.
# Empty on purpose: Ethiopia has no land, and without a file of its own it would load the army of 1933.
units = {
}
"""


def unit_files() -> dict[str, str]:
    """File stem -> full text of mod/history/units/<stem>.txt."""
    return {**{f"DHGE_1938_{tag}": render(power) for tag, power in forces().items()}, "DHGE_1938_ETH": ETHIOPIA}
