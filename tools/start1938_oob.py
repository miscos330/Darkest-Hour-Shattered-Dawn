"""Armies, air forces and navies of Germany, Czechoslovakia and Poland on 28 September 1938.

build_1938_bookmark.py writes the texts of unit_files() to mod/history/units/ and adds the set_oob lines.
Templates, ships and Polish garrisons are read from the existing unit files and then changed, so a later edit
of those files carries over. Numbers and places follow the design book (2.2) and 调研_forces.md (3 to 5); the Czech
order of battle has its own source, named there.

The stockpiles stay below half of what the divisions are short of; otherwise a low equipment level would be gone
after the first reinforcement round. Tanks are the exception: they stand for units that have no division here.

Facts about the unit files that shaped this module:
- A division is given its equipment for free, times start_equipment_factor, in the newest type the country has the
  technology for. A type from a missing technology leaves the slot empty: required_techs() lists what is needed.
- Air wings and ships have no such factor. The low readiness of the Luftwaffe is shown by the 450 aircraft kept
  in the stockpile instead of in wings.
- DH_on_monthly.txt disbands every unit of an AI Germany whose template is called "Infanterie-Division", so the
  1938 template needs another name.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

if __package__:
    from .pdx_parser import Node, children_of, first_scalar, get_nodes, parse_file, strip_quotes
else:
    from pdx_parser import Node, children_of, first_scalar, get_nodes, parse_file, strip_quotes

UNITS_DIR = Path(__file__).resolve().parent.parent / "mod" / "history" / "units"
START = date(1938, 9, 28)

# Templates the plot looks up by name. They are locked: nobody can train a second one or edit it away.
PLOT_TEMPLATES = {
    "potsdam": "23. Infanterie-Division (Potsdam)",
    "landsberg": "Infanterie-Regiment 50 (Landsberg)",
    "light_1": "1. leichte Division",
    "leibstandarte": "SS-Infanterie-Regiment (mot.)",
}
# Templates without a unit: GER_Unternehmen_Merkur and CZE_Government_in_Exile.5 create divisions from them.
EVENT_TEMPLATES = {"GER": "Fallschirmjäger-Division", "CZE": "Jezdecká Brigáda"}


# ------------------------------------------------------------------------------------------------ model
@dataclass(frozen=True)
class Slot:
    kind: str
    x: int
    y: int


@dataclass(frozen=True)
class Template:
    name: str
    group: str | None
    regiments: tuple[Slot, ...]
    support: tuple[Slot, ...]
    locked: bool = False
    priority: int | None = None

    @property
    def battalions(self) -> int:
        return len(self.regiments)


@dataclass(frozen=True)
class Unit:
    template: str
    location: int
    experience: float
    equipment: float
    number: int | None = None  # position in the template's name list
    name: str | None = None  # used when there is no number
    variants: tuple[str, ...] = ()
    officer: tuple[str, str] | None = None  # name, portrait
    note: str = ""


@dataclass(frozen=True)
class Ship:
    name: str
    definition: str
    equipment: str


@dataclass(frozen=True)
class TaskForce:
    name: str
    base: int
    ships: tuple[Ship, ...]


@dataclass(frozen=True)
class Fleet:
    name: str
    base: int
    task_forces: tuple[TaskForce, ...]


@dataclass(frozen=True)
class Line:
    equipment: str
    factories: int
    progress: float = 0.2
    amount: int | None = None  # ships only


@dataclass(frozen=True)
class Force:
    tag: str
    templates: tuple[Template, ...]
    units: tuple[Unit, ...]
    fleets: tuple[Fleet, ...]
    wings: tuple[tuple[int, str, int], ...]  # state, equipment, aircraft
    stockpile: dict[str, int]
    lines: tuple[Line, ...]
    efficiency: int

    def template(self, name: str) -> Template:
        return next(t for t in self.templates if t.name == name)

    @property
    def battalions(self) -> int:
        return sum(self.template(u.template).battalions for u in self.units)


# ------------------------------------------------------------------------------- reading the older files
def _nodes(stem: str) -> list[Node]:
    return parse_file(UNITS_DIR / f"{stem}.txt")


def _slots(block: Node, key: str) -> tuple[Slot, ...]:
    return tuple(
        Slot(n.key or "", int(first_scalar(children_of(n), "x") or 0), int(first_scalar(children_of(n), "y") or 0))
        for part in get_nodes(children_of(block), key)
        for n in children_of(part)
    )


def read_template(stem: str, name: str) -> Template:
    for node in get_nodes(_nodes(stem), "division_template"):
        fields = children_of(node)
        if strip_quotes(first_scalar(fields, "name")) != name:
            continue
        group = first_scalar(fields, "division_names_group")
        priority = first_scalar(fields, "priority")
        return Template(
            name,
            strip_quotes(group) if group else None,
            _slots(node, "regiments"),
            _slots(node, "support"),
            first_scalar(fields, "is_locked") == "yes",
            int(priority) if priority else None,
        )
    raise ValueError(f"{stem}.txt has no template {name!r}")


def read_divisions(stem: str) -> list[tuple[str, int, int]]:
    """Template, number and province of every numbered division of a file."""
    out = []
    for units in get_nodes(_nodes(stem), "units"):
        for div in get_nodes(children_of(units), "division"):
            fields = children_of(div)
            numbered = get_nodes(fields, "division_name")
            if numbered:
                out.append((
                    strip_quotes(first_scalar(fields, "division_template")),
                    int(first_scalar(children_of(numbered[0]), "name_order") or 0),
                    int(first_scalar(fields, "location") or 0),
                ))
    return out


def read_officer(stem: str, *, number: int | None = None, name: str | None = None, template: str = "") -> tuple[str, str]:
    """Name and portrait of the officer of one division, found by its number or its explicit name."""
    for units in get_nodes(_nodes(stem), "units"):
        for div in get_nodes(children_of(units), "division"):
            fields = children_of(div)
            numbered = get_nodes(fields, "division_name")
            order = first_scalar(children_of(numbered[0]), "name_order") if numbered else None
            if name is not None:
                if strip_quotes(first_scalar(fields, "name")) != name:
                    continue
            elif order != str(number) or strip_quotes(first_scalar(fields, "division_template")) != template:
                continue
            officer = children_of(get_nodes(fields, "officer")[0])
            army = get_nodes(children_of(get_nodes(officer, "portraits")[0]), "army")[0]
            return strip_quotes(first_scalar(officer, "name")), strip_quotes(first_scalar(children_of(army), "large"))
    raise ValueError(f"{stem}.txt has no officer for {name or number}")


def read_ships(stem: str) -> dict[str, Ship]:
    out: dict[str, Ship] = {}
    for units in get_nodes(_nodes(stem), "units"):
        for fleet in get_nodes(children_of(units), "fleet"):
            for force in get_nodes(children_of(fleet), "task_force"):
                for node in get_nodes(children_of(force), "ship"):
                    fields = children_of(node)
                    name = strip_quotes(first_scalar(fields, "name"))
                    equipment = children_of(get_nodes(fields, "equipment")[0])[0].key or ""
                    out[name] = Ship(name, first_scalar(fields, "definition") or "", equipment)
    return out


# ------------------------------------------------------------------------------------- template building
def columns(*cols: tuple[str, ...]) -> tuple[Slot, ...]:
    return tuple(Slot(kind, x, y) for x, col in enumerate(cols) for y, kind in enumerate(col))


def support(*kinds: str) -> tuple[Slot, ...]:
    return tuple(Slot(kind, 0, y) for y, kind in enumerate(kinds))


def add_to_column(template: Template, x: int, *kinds: str) -> Template:
    start = max((s.y for s in template.regiments if s.x == x), default=-1) + 1
    extra = tuple(Slot(kind, x, start + i) for i, kind in enumerate(kinds))
    return replace(template, regiments=template.regiments + extra)


# ---------------------------------------------------------------------------------------------- Germany
def _german_templates() -> dict[str, Template]:
    line = add_to_column(
        read_template("GER_1933", "Infanterie-Division"), 3,
        "artillery_battalion", "artillery_battalion", "anti_tank_battalion",
    )
    line = replace(line, name="Infanterie-Division 1938", group="GER_INF_01",
                   support=support("engineer", "recon", "signal_company", "field_hospital"))
    light = replace(read_template("GER_AUS_Anschluss", "Leichte Panzer-Division"), name="Leichte Division 1938")
    return {t.name: t for t in (
        line,
        replace(line, name=PLOT_TEMPLATES["potsdam"], locked=True),
        # The regiment at Landsberg is the third one of the 3rd Division.
        replace(line, name="3. Infanterie-Division (ohne IR 50)", regiments=tuple(s for s in line.regiments if s.x != 2)),
        Template(PLOT_TEMPLATES["landsberg"], None, columns(("infantry",) * 3), (), locked=True),
        Template("Infanterie-Division (mot.) 1938", "GER_MOT_01",
                 columns(("motorized",) * 4, ("motorized",) * 3, ("motorized_artillery_battalion",) * 2),
                 support("engineer", "mot_recon", "signal_company")),
        replace(read_template("GER_Panzertruppen", "Panzer-Division"), name="Panzer-Division 1938"),
        light,
        replace(light, name=PLOT_TEMPLATES["light_1"], locked=True),
        replace(read_template("GER_AUS_Anschluss", "Gebirgs-Division"), name="Gebirgs-Division 1938"),
        replace(read_template("GER_1933", "Kavallerie-Division"), name="Kavallerie-Brigade", group="GER_CAV_02"),
        replace(read_template("GER_TrainingDivisions", "Infanterie-Division (Ersatz)"), name="Reserve-Division 1938"),
        read_template("GER_SS_LSSAH", PLOT_TEMPLATES["leibstandarte"]),
        # Same name as in GER_SS_VT.txt: the decision that forms the SS-VT division disbands this template.
        Template("SS-Verfügungstruppe", None, columns(("SS_motorized",) * 3), support("signal_company"), True, 0),
        Template("SS-Totenkopfstandarte", None, columns(("SS_infantry",) * 3), support("signal_company"), True, 0),
        Template("Regiment General Göring", None,
                 columns(("motorized",), ("motorized_anti_air_battalion",) * 2), (), True, 0),
        read_template("GER_Fallschirmtruppen", EVENT_TEMPLATES["GER"]),
    )}


# The divisions are known only as counts per army; which number stood where is a reconstruction from the home bases.
GERMAN_INFANTRY: tuple[tuple[str, tuple[tuple[int, int], ...]], ...] = (
    ("2. Armee, Cosel", ((8, 9511), (28, 9511), (22, 9457), (30, 9457), (6, 6485), (16, 6485))),
    ("8. Armee, Freiburg in Schlesien", ((18, 15108), (32, 15108), (12, 3485), (19, 3485))),
    ("IV. Armeekorps, Herrnhut", ((4, 3514), (14, 9535))),
    ("10. Armee, Schwandorf", ((24, 11404), (9, 15974), (31, 3571))),
    ("12. Armee, Passau", ((7, 9681), (10, 9681), (17, 532), (27, 532), (45, 9681), (5, 532), (15, 532), (25, 9681))),
    ("14. Armee, Wien", ((44, 6739),)),
    ("Westen", ((26, 587), (34, 9575), (33, 11547), (36, 11547), (35, 3530))),
    ("Ostpreußen", ((1, 6332), (21, 6332), (11, 6375))),
)
GERMAN_RESERVES = ((52, 587), (69, 9575), (79, 11547), (73, 3530), (68, 11415), (56, 3535), (62, 9570))


def _german_units() -> tuple[Unit, ...]:
    out: list[Unit] = []
    for army, divisions in GERMAN_INFANTRY:
        for number, province in divisions:
            officer = None
            if number in (44, 45):
                officer = read_officer("GER_AUS_Anschluss", number=number, template="Infanterie-Division")
            out.append(Unit("Infanterie-Division 1938", province, 0.10, 0.85, number, officer=officer, note=army))

    home = "Wehrkreis III, nicht an der Grenze"
    out += [
        Unit(PLOT_TEMPLATES["potsdam"], 3499, 0.10, 0.85, 23, note=home),
        Unit("3. Infanterie-Division (ohne IR 50)", 9496, 0.10, 0.85, 3, note=home),
        Unit(PLOT_TEMPLATES["landsberg"], 6236, 0.10, 0.85, name="Infanterie-Regiment 50", note=home),
    ]
    out += [Unit("Infanterie-Division (mot.) 1938", p, 0.10, 0.75, n, note=army) for n, p, army in (
        (2, 11404, "10. Armee"), (13, 15974, "10. Armee"), (29, 3571, "10. Armee"), (20, 11666, "14. Armee"))]
    out += [Unit("Panzer-Division 1938", p, 0.15, 0.80, n, variants=("Light_Tank_equipment_1936",), note=army)
            for n, p, army in ((3, 9511, "2. Armee"), (1, 15974, "10. Armee"), (2, 11666, "14. Armee"))]
    # GER_LARM_01 counts by the later panzer division: 6 is the 1st and 9 the 4th light division. Case Green gives the
    # 2nd Army one as well, but the 3rd was only raised in November 1938, so that unit gets no number.
    pz1 = ("Light_Tank_equipment_1934",)
    out += [
        Unit(PLOT_TEMPLATES["light_1"], 6524, 0.10, 0.70, 6, variants=pz1, note="10. Armee, noch in Thüringen"),
        Unit("Leichte Division 1938", 9457, 0.10, 0.70, name="Leichte Division (2. Armee)", variants=pz1, note="2. Armee"),
        Unit("Leichte Division 1938", 9527, 0.10, 0.70, 9, variants=pz1, note="14. Armee",
             officer=read_officer("GER_AUS_Anschluss", number=9, template="Leichte Panzer-Division")),
        Unit("Gebirgs-Division 1938", 9681, 0.12, 0.80, 1, note="12. Armee"),
        Unit("Gebirgs-Division 1938", 9527, 0.12, 0.80, 2, note="14. Armee",
             officer=read_officer("GER_AUS_Anschluss", number=2, template="Gebirgs-Division")),
        Unit("Gebirgs-Division 1938", 6739, 0.12, 0.80, 3, note="14. Armee"),
        Unit("Kavallerie-Brigade", 6332, 0.10, 0.80, 1, note="Ostpreußen"),
    ]
    out += [Unit("Reserve-Division 1938", p, 0.0, 0.50, n, note="Übungsdivisionen") for n, p in GERMAN_RESERVES]
    # Where the main body of the Leibstandarte was on this day is unknown; the plot may move it.
    lssah = next(u for u in get_nodes(children_of(get_nodes(_nodes("GER_SS_LSSAH"), "units")[0]), "division"))
    out.append(Unit(
        PLOT_TEMPLATES["leibstandarte"], 6521, 0.10, 0.90, name=strip_quotes(first_scalar(children_of(lssah), "name")),
        officer=read_officer("GER_SS_VT", name="Leibstandarte-SS Adolf Hitler"), note="SS"))
    out += [Unit("SS-Verfügungstruppe", p, 0.10, 0.85, name=n, note="SS") for n, p in (
        ("SS-Standarte „Deutschland“", 692), ("SS-Standarte „Germania“", 9347), ("SS-Standarte „Der Führer“", 11666))]
    out += [Unit("SS-Totenkopfstandarte", p, 0.0, 0.55, name=n, note="SS, dem Heer unterstellt") for n, p in (
        ("2. SS-Totenkopfstandarte „Brandenburg“", 15715), ("3. SS-Totenkopfstandarte „Thüringen“", 514))]
    # Barracks in Berlin-Reinickendorf; where it was on this very day is unknown.
    out.append(Unit("Regiment General Göring", 6521, 0.10, 0.90, name="Regiment General Göring", note="Luftwaffe"))
    return tuple(out)


# In commission on 28 September 1938. Z 11 to Z 13 and Z 18 onwards, Scharnhorst and U 38 follow later.
DESTROYERS_1938 = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 14, 15, 16, 17)
COASTAL_BOATS = tuple(range(1, 25))  # type II
OCEAN_BOATS = (*range(25, 38), 45, 51)  # types I, VII and IX


def _german_fleets() -> tuple[Fleet, ...]:
    old = read_ships("GER_1933")

    def keep(*names: str) -> tuple[Ship, ...]:
        return tuple(old[n] for n in names)

    def destroyers(*numbers: int) -> tuple[Ship, ...]:
        return tuple(Ship(f"Z {n}", "destroyer", "DD_equipment_1936") for n in numbers)

    def boats(*numbers: int) -> tuple[Ship, ...]:
        return tuple(Ship(f"U-{n}", "submarine", "SS_equipment_1933" if n in COASTAL_BOATS else "SS_equipment_1936")
                     for n in numbers)

    armoured = tuple(Ship(n, "heavy_cruiser", "CA_equipment_1933")
                     for n in ("Deutschland", "Admiral Scheer", "Admiral Graf Spee"))
    # The 1933 file gives the light cruiser Emden the hull of a heavy cruiser.
    emden = replace(old["Emden"], equipment="CL_equipment_1922")
    wilhelmshaven, kiel, swinemuende = 241, 6389, 6282
    return (
        Fleet("Kriegsmarine", wilhelmshaven, (
            TaskForce("Panzerschiffe", wilhelmshaven, (
                Ship("Gneisenau", "battleship", "BB_equipment_1933"), *armoured, *destroyers(5, 6, 7, 8, 14, 15, 16, 17))),
            TaskForce("Aufklärungsstreitkräfte", kiel, (
                Ship("Nürnberg", "light_cruiser", "CL_equipment_1933"),
                *keep("Leipzig", "Königsberg", "Karlsruhe", "Köln"), emden, *destroyers(1, 2, 3, 4, 9, 10))),
            TaskForce("Torpedoboote", wilhelmshaven, keep(
                "Wolf", "Iltis", "Jaguar", "Leopard", "Luchs", "Tiger",
                "Möwe", "Falke", "Greif", "Kondor", "Albatros", "Seeadler")),
            TaskForce("Linienschiffe", swinemuende, keep("Schlesien", "Schleswig-Holstein")),
        )),
        Fleet("Unterseeboote", kiel, (
            TaskForce("Küstenboote", kiel, boats(*COASTAL_BOATS)),
            TaskForce("Hochseeboote", wilhelmshaven, boats(*OCEAN_BOATS)),
        )),
    )


def built(laid_down: date, commissioned: date) -> float:
    """Share of the building time that had passed on the start date."""
    return round((START - laid_down) / (commissioned - laid_down), 2)


def germany() -> Force:
    return Force(
        "GER",
        tuple(_german_templates().values()),
        _german_units(),
        _german_fleets(),
        wings=(
            (57, "Fighter_equipment_1933", 60), (56, "Fighter_equipment_1933", 60), (58, "Fighter_equipment_1933", 60),
            (768, "Fighter_equipment_1933", 60), (52, "Fighter_equipment_1933", 60),
            (1057, "Fighter_equipment_1936", 70), (66, "Fighter_equipment_1936", 75), (4, "Fighter_equipment_1936", 75),
            (64, "Tactical_Bomber_equipment_1936", 100), (66, "Tactical_Bomber_equipment_1936", 100),
            (61, "Tactical_Bomber_equipment_1936", 100), (52, "Tactical_Bomber_equipment_1936", 100),
            (4, "Tactical_Bomber_equipment_1936", 50), (50, "Tactical_Bomber_equipment_1936", 50),
            (63, "Tactical_Bomber_equipment_1936", 50), (57, "Tactical_Bomber_equipment_1936", 50),
            (1385, "Tactical_Bomber_equipment_1936", 50),
            (66, "Attacker_equipment_1936", 120), (52, "Attacker_equipment_1936", 100),
            (56, "Naval_Bomber_equipment_1925", 60), (63, "Naval_Bomber_equipment_1925", 50),
        ),
        stockpile={
            "Small_Arms_equipment_1935": 3000, "Support_equipment_1": 300, "Artillery_equipment_1935": 120,
            "Anti_Tank_Gun_equipment_1935": 100, "Anti_Aircraft_Gun_equipment_1935": 120, "Motorized_equipment_1932": 400,
            "Armored_Car_equipment_1926": 40, "Light_Tank_equipment_1934": 150,
            "Fighter_equipment_1933": 50, "Fighter_equipment_1936": 70, "Tactical_Bomber_equipment_1936": 250,
            "Attacker_equipment_1936": 60, "Naval_Bomber_equipment_1925": 20,
        },
        lines=(
            Line("Small_Arms_equipment_1935", 23), Line("Heavy_Weapons_equipment_1936", 8), Line("Support_equipment_1", 8),
            Line("Artillery_equipment_1935", 12), Line("Anti_Tank_Gun_equipment_1935", 5),
            Line("Anti_Aircraft_Gun_equipment_1935", 5), Line("Motorized_equipment_1932", 8),
            Line("Armored_Car_equipment_1936", 2), Line("Light_Tank_equipment_1936", 5),
            Line("Medium_Tank_equipment_1936", 1), Line("Fighter_equipment_1936", 5),
            Line("Tactical_Bomber_equipment_1936", 5), Line("Attacker_equipment_1936", 3),
            Line("BB_equipment_1933", 3, built(date(1935, 6, 15), date(1939, 1, 7)), 1),  # Scharnhorst
            Line("BB_equipment_1933", 3, built(date(1936, 7, 1), date(1940, 8, 24)), 1),  # Bismarck
            Line("BB_equipment_1933", 2, built(date(1936, 11, 2), date(1941, 2, 25)), 1),  # Tirpitz
            Line("CV_equipment_1933", 1, 0.45, 1),  # Graf Zeppelin, launched in December 1938 and never completed
            Line("CA_equipment_1936", 1, built(date(1935, 7, 6), date(1939, 4, 29)), 1),  # Admiral Hipper
            Line("CA_equipment_1936", 1, built(date(1936, 8, 15), date(1939, 9, 20)), 2),  # Blücher, Prinz Eugen
            Line("DD_equipment_1936", 2, 0.90, 5),
            Line("SS_equipment_1936", 2, 0.80, 8),
        ),
        efficiency=50,
    )


# --------------------------------------------------------------------------------------- Czechoslovakia
# number -> province. Armies as in the table of contents of Hamák and Vondrovský, Mobilizovaná československá armáda
# 1938 (30 September). The provinces follow the known headquarters, moved forward where the frontier would be open.
CZECH_INFANTRY: tuple[tuple[str, dict[int, int]], ...] = (
    ("1. armáda, Čechy", {2: 6418, 5: 5283, 3: 11432, 17: 9414, 18: 3418}),
    ("2. armáda, severní Morava", {7: 445, 8: 6590}),
    ("3. armáda, Slovensko", {10: 3537, 11: 6561}),
    ("4. armáda, jižní Morava", {6: 557, 14: 3718, 19: 11401, 20: 11511}),
    ("Hlavní velitelství, záloha", {4: 583, 9: 9692, 12: 13634, 13: 569, 15: 9539, 16: 9567, 21: 15104, 22: 11556}),
)
# In peacetime there were 17 divisions. The 1st is not in this order of battle, the staff of the 13th had taken over
# border area 34 in May and the mobilisation raised a new 13th.
CZECH_RAISED = (13, 18, 19, 20, 21, 22)
CZECH_FAST = ((1, 11542, 0.15, 0.80), (2, 3569, 0.15, 0.80), (3, 16777, 0.10, 0.50), (4, 13657, 0.10, 0.50))
CZECH_GROUPS = ((1, 3585), (2, 11525), (3, 7857), (4, 6470))  # 1st Army, but the 2nd group 4th Army
CZECH_BORDER = (
    (32, 9555), (33, 14680), (34, 11414), (35, 16860),  # 1st Army
    (36, 15107), (37, 6562),  # 2nd Army
    (39, 11679), (40, 9537), (41, 6573), (42, 11536),  # 3rd Army
    (31, 543), (38, 557),  # 4th Army
)


def czechoslovakia() -> Force:
    old = read_template("CZE_1933", "Pěší Divise")
    guns = [s for s in old.regiments if s.kind == "artillery_battalion"][:2]
    infantry = Template(
        "Pěší divise 1938", "CZE_INF_01",
        tuple(s for s in old.regiments if s.kind == "infantry" and s.x < 3) + tuple(replace(s, x=3) for s in guns),
        old.support + (Slot("anti_tank_company", 0, len(old.support)),),
    )
    templates = (
        infantry,
        Template("Rychlá divise", "CZE_QUI_01", columns(
            ("cavalry",) * 3, ("motorized",) * 2, ("light_armor",) * 2, ("motorized_artillery_battalion",)),
            read_template("CZE_1933", "Jezdecká Brigáda").support),
        # Both commanded several border and infantry regiments with artillery, about 138 border battalions in all.
        Template("Hraniční skupina", "CZE_INFB_01", columns(
            ("garrison",) * 3, ("garrison",) * 3, ("infantry",) * 3, ("artillery_battalion",) * 2),
            support("anti_tank_company")),
        Template("Hraniční oblast", None, columns(
            ("garrison",) * 4, ("garrison",) * 4, ("infantry",) * 3, ("artillery_battalion",) * 2),
            support("anti_tank_company")),
        read_template("CZE_1933", EVENT_TEMPLATES["CZE"]),
    )
    units: list[Unit] = []
    for army, divisions in CZECH_INFANTRY:
        for number, province in divisions.items():
            experience, equipment = (0.05, 0.65) if number in CZECH_RAISED else (0.18, 0.85)
            units.append(Unit(infantry.name, province, experience, equipment, number, note=army))
    units += [Unit("Rychlá divise", p, xp, eq, n, variants=("Light_Tank_equipment_1936",), note="Rychlé divise")
              for n, p, xp, eq in CZECH_FAST]
    units += [Unit("Hraniční skupina", p, 0.05, 0.60, n, note="Skupiny") for n, p in CZECH_GROUPS]
    units += [Unit("Hraniční oblast", p, 0.10, 0.70, name=f"Hraniční oblast {n}", note="Hraniční oblasti")
              for n, p in CZECH_BORDER]
    return Force(
        "CZE", templates, tuple(units), (),
        wings=(
            (9, "Fighter_equipment_1933", 120), (75, "Fighter_equipment_1933", 100), (70, "Fighter_equipment_1933", 50),
            (9, "Fighter_Bomber_equipment_1933", 60), (75, "Fighter_Bomber_equipment_1933", 60),
            (71, "Fighter_Bomber_equipment_1933", 30),
            (9, "Tactical_Bomber_equipment_1933", 40), (75, "Tactical_Bomber_equipment_1933", 40),
        ),
        # The four fast divisions hold about 310 vz. 35; the older vz. 34 and vz. 33 wait here.
        stockpile={
            "Small_Arms_equipment_1935": 3000, "Support_equipment_1": 110, "Artillery_equipment_1935": 100,
            "Anti_Tank_Gun_equipment_1935": 50, "Anti_Aircraft_Gun_equipment_1935": 180, "Motorized_equipment_1932": 150,
            "Light_Tank_equipment_1934": 50, "Light_Tank_equipment_1926": 70,
            "Fighter_equipment_1933": 50, "Fighter_Bomber_equipment_1933": 30,
        },
        lines=(
            Line("Small_Arms_equipment_1935", 6), Line("Support_equipment_1", 2), Line("Artillery_equipment_1935", 4),
            Line("Anti_Tank_Gun_equipment_1935", 2), Line("Anti_Aircraft_Gun_equipment_1935", 2),
            Line("Light_Tank_equipment_1936", 2), Line("Motorized_equipment_1932", 1), Line("Fighter_equipment_1933", 1),
        ),
        efficiency=100,
    )


# ---------------------------------------------------------------------------------------------- Poland
POLISH_INFANTRY, POLISH_MOUNTAIN, POLISH_CAVALRY = "Dywizja Piechoty", "Dywizja Piechoty Górskiej", "Brygada Kawalerii"
BIELSKO, KATOWICE = 13219, 6464

# The 1933 file puts these divisions in the wrong province for the garrison its own comment names.
POLISH_GARRISONS = {
    (POLISH_INFANTRY, 7): 11428,  # Częstochowa
    (POLISH_INFANTRY, 9): 402,  # Siedlce
    (POLISH_INFANTRY, 13): 6557,  # Równe
    (POLISH_INFANTRY, 16): 16476,  # Grudziądz
    (POLISH_INFANTRY, 20): 9304,  # Baranowicze
    (POLISH_MOUNTAIN, 22): 3434,  # Przemyśl
    (POLISH_INFANTRY, 24): 6522,  # Jarosław
    (POLISH_INFANTRY, 26): 11492,  # Skierniewice
    (POLISH_INFANTRY, 29): 13721,  # Grodno
    (POLISH_CAVALRY, 2): 9558,  # Brody
    (POLISH_CAVALRY, 4): 3254,  # Suwałki
    (POLISH_CAVALRY, 8): 6557,  # Równe
    (POLISH_CAVALRY, 9): 9304,  # Baranowicze
    (POLISH_CAVALRY, 14): 279,  # moved from Toruń to Bydgoszcz in 1934
}
# Bortnowski's group facing Teschen; the 23rd Division stays at Katowice.
TESCHEN_GROUP = {(POLISH_INFANTRY, 4): BIELSKO, (POLISH_MOUNTAIN, 21): BIELSKO, (POLISH_CAVALRY, 7): BIELSKO,
                 (POLISH_INFANTRY, 23): KATOWICE}


def poland() -> Force:
    motorised = Template(
        "10. Brygada Kawalerii (zmot.)", "POL_CAV_03",
        columns(("motorized",) * 2, ("artillery_battalion_light",), ("motorized_anti_tank_battalion",)),
        support("engineer", "armored_car_recon"),
    )
    templates = (
        read_template("POL_1933", POLISH_INFANTRY),
        read_template("POL_1933", POLISH_MOUNTAIN),
        # The list with the numbered brigades closes in April 1937; this one has the regional names.
        replace(read_template("POL_1933", POLISH_CAVALRY), group="POL_CAV_03"),
        motorised,
    )
    units: list[Unit] = []
    for template, number, province in read_divisions("POL_1933"):
        key = (template, number)
        if template == "Dywizja Kawalerii":
            # Dissolved in 1937; its regiments at Warsaw became the Masovian brigade, number 1 of the list.
            key = (POLISH_CAVALRY, 1)
        elif key == (POLISH_CAVALRY, 17):
            continue  # Hrubieszów brigade, dissolved in 1937
        elif key == (POLISH_CAVALRY, 10):
            units.append(Unit(motorised.name, 9095, 0.26, 0.60, 10, note="Rzeszów"))
            continue
        massed = key in TESCHEN_GROUP
        units.append(Unit(
            key[0], TESCHEN_GROUP.get(key, POLISH_GARRISONS.get(key, province)), 0.26, 0.85 if massed else 0.60, key[1],
            note="Samodzielna Grupa Operacyjna „Śląsk”" if massed else "Garnizony"))
    old = read_ships("POL_1933")
    gdynia = 9263
    fleet = Fleet("Marynarka Wojenna", gdynia, (
        TaskForce("Dywizjon Kontrtorpedowców", gdynia, (
            Ship("ORP Grom", "destroyer", "DD_equipment_1936"), Ship("ORP Błyskawica", "destroyer", "DD_equipment_1936"),
            old["ORP Burza"], old["ORP Wicher"])),
        TaskForce("Dywizjon Okrętów Podwodnych", gdynia, (old["ORP Rys"], old["ORP Wilk"], old["ORP Zbik"])),
    ))
    return Force(
        "POL", templates, tuple(units), (fleet,),
        wings=(
            (10, "Fighter_equipment_1933", 60), (86, "Fighter_equipment_1933", 25), (88, "Fighter_equipment_1933", 20),
            (91, "Fighter_equipment_1933", 25), (798, "Fighter_equipment_1933", 25), (805, "Fighter_equipment_1933", 25),
            (88, "Fighter_Bomber_equipment_1933", 30), (10, "Fighter_Bomber_equipment_1933", 25),
            (91, "Fighter_Bomber_equipment_1933", 25), (10, "Tactical_Bomber_equipment_1933", 40),
        ),
        stockpile={
            "Small_Arms_equipment_1935": 3500, "Support_equipment_1": 250, "Artillery_equipment_1935": 120,
            "Anti_Aircraft_Gun_equipment_1935": 40, "Motorized_equipment_1932": 60,
            "Light_Tank_equipment_1934": 100, "Light_Tank_equipment_1926": 250,
        },
        lines=(
            Line("Small_Arms_equipment_1935", 5), Line("Support_equipment_1", 2), Line("Artillery_equipment_1935", 3),
            Line("Anti_Tank_Gun_equipment_1935", 2), Line("Anti_Aircraft_Gun_equipment_1935", 1),
            Line("Light_Tank_equipment_1934", 1), Line("Motorized_equipment_1932", 1), Line("Fighter_equipment_1933", 1),
            Line("SS_equipment_1936", 2, built(date(1936, 8, 14), date(1939, 2, 2)), 2),  # Orzeł, Sęp
        ),
        efficiency=100,
    )


def forces() -> dict[str, Force]:
    return {f.tag: f for f in (germany(), czechoslovakia(), poland())}


# ------------------------------------------------------------------------------------------- technologies
EQUIPMENT_TECH = {"Support_equipment_1": "Support_Company"}  # all others: the name without "_equipment"
BATTALION_TECH = {
    "motorized": "Motorized_1932", "mountaineers": "Mountain_Warfare", "garrison": "Heavy_Weapons_1905",
    "SS_infantry": "GER_SS_VT", "SS_motorized": "GER_SS_VT",
    "motorized_artillery_battalion": "Motor_Compatible_Carriage",
    "engineer": "Engineers", "recon": "Recon_1900", "mot_recon": "Recon_1916", "armored_car_recon": "Recon_1924",
    "signal_company": "Signal_Company_1914", "field_hospital": "Field_Hospital_1900",
    "logistics_company": "Logistics_Company_1900",
}
# Battalions that are open from the start, but whose weapon has no older type than this.
WEAPON_TECH = {
    "anti_tank_battalion": "Anti_Tank_Gun_1935", "motorized_anti_tank_battalion": "Anti_Tank_Gun_1935",
    "anti_tank_company": "Anti_Tank_Gun_1935",
}


def equipment_tech(equipment: str) -> str:
    return EQUIPMENT_TECH.get(equipment, equipment.replace("_equipment", ""))


def _equipment_used(force: Force) -> set[str]:
    return (
        {v for u in force.units for v in u.variants}
        | {s.equipment for f in force.fleets for t in f.task_forces for s in t.ships}
        | {equipment for _, equipment, _ in force.wings}
        | set(force.stockpile)
        | {line.equipment for line in force.lines}
    )


def required_techs() -> dict[str, set[str]]:
    """Every technology the three unit files rely on, including the ones the countries already have in 1933."""
    out = {}
    for tag, force in forces().items():
        kinds = {s.kind for t in force.templates for s in t.regiments + t.support}
        out[tag] = (
            {equipment_tech(e) for e in _equipment_used(force)}
            | {BATTALION_TECH[k] for k in kinds if k in BATTALION_TECH}
            | {WEAPON_TECH[k] for k in kinds if k in WEAPON_TECH}
        )
    return out


# --------------------------------------------------------------------------------------------- rendering
def _block(key: str, body: list[str]) -> list[str]:
    return [f"{key} = {{", *(f"\t{line}" for line in body), "}"]


def _render_template(t: Template) -> list[str]:
    body = [f'name = "{t.name}"']
    if t.group:
        body.append(f"division_names_group = {t.group}")
    body += _block("regiments", [f"{s.kind} = {{ x = {s.x} y = {s.y} }}" for s in t.regiments])
    if t.support:
        body += _block("support", [f"{s.kind} = {{ x = {s.x} y = {s.y} }}" for s in t.support])
    if t.locked:
        body.append("is_locked = yes")
    if t.priority is not None:
        body.append(f"priority = {t.priority}")
    return _block("division_template", body)


def _render_unit(u: Unit, tag: str) -> list[str]:
    if u.number is not None:
        body = _block("division_name", ["is_name_ordered = yes", f"name_order = {u.number}"])
    else:
        body = [f'name = "{u.name}"']
    if u.officer:
        name, portrait = u.officer
        images = [f'small = "{portrait}"', f'large = "{portrait}"']
        body += _block("officer", [f'name = "{name}"', *_block("portraits", _block("army", images))])
    body += [
        f"location = {u.location}",
        f'division_template = "{u.template}"',
        f"start_experience_factor = {u.experience:.2f}",
        f"start_equipment_factor = {u.equipment:.2f}",
    ]
    if u.variants:
        variants = " ".join(f'{v} = {{ owner = "{tag}" }}' for v in u.variants)
        body.append(f"force_equipment_variants = {{ {variants} }}")
    return _block("division", body)


def _render_fleet(f: Fleet, tag: str) -> list[str]:
    body = [f'name = "{f.name}"', f"naval_base = {f.base}"]
    for force in f.task_forces:
        body += _block("task_force", [
            f'name = "{force.name}"',
            f"location = {force.base}",
            *(f'ship = {{ name = "{s.name}" definition = {s.definition} '
              f"equipment = {{ {s.equipment} = {{ amount = 1 owner = {tag} }} }} }}" for s in force.ships),
        ])
    return _block("fleet", body)


def _render_wings(force: Force) -> list[str]:
    states = dict.fromkeys(state for state, _, _ in force.wings)
    return _block("air_wings", [
        line
        for state in states
        for line in _block(str(state), [
            f'{equipment} = {{ owner = "{force.tag}" amount = {amount} }}'
            for where, equipment, amount in force.wings if where == state])
    ])


def _render_effects(force: Force) -> list[str]:
    body: list[str] = []
    for equipment, amount in force.stockpile.items():
        body.append(f"add_equipment_to_stockpile = {{ type = {equipment} amount = {amount} producer = {force.tag} }}")
    for line in force.lines:
        entry = _block("equipment", [f"type = {line.equipment}", f'creator = "{force.tag}"'])
        entry += [f"requested_factories = {line.factories}", f"progress = {line.progress:.2f}"]
        entry.append(f"amount = {line.amount}" if line.amount else f"efficiency = {force.efficiency}")
        body += _block("add_equipment_production", entry)
    return _block("instant_effect", body)


def render(force: Force) -> str:
    lines = [f"# Generated by tools/build_1938_bookmark.py from tools/start1938_oob.py: {force.tag} on 28 September 1938."]
    for template in force.templates:
        lines += _render_template(template)
    body: list[str] = []
    note = ""
    for unit in force.units:
        if unit.note != note:
            note = unit.note
            body.append(f"# {note}")
        body += _render_unit(unit, force.tag)
    for fleet in force.fleets:
        body += _render_fleet(fleet, force.tag)
    lines += _block("units", body)
    lines += _render_wings(force)
    lines += _render_effects(force)
    return "\n".join(lines) + "\n"


def unit_files() -> dict[str, str]:
    """File stem -> full text of mod/history/units/<stem>.txt."""
    return {f"DHGE_1938_{tag}": render(force) for tag, force in forces().items()}
