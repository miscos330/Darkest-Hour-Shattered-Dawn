"""Armies, air forces and navies of the Spanish Civil War on 28 September 1938.

unit_files() returns three files for mod/history/units/:
- DHGE_1938_SPA        the People's Army, set as the order of battle of SPA in its 1938 block
- DHGE_1938_SPA_south  five divisions in provinces that lie in Nationalist states; loaded by the start effect after it
                       has handed those provinces to the Republic. It uses the templates of the first file.
- DHGE_1938_SPN        the Nationalists; loaded by the start effect right after their country was created

SPN is a tag alias of a country the game creates while it runs. It has no country file, and everything it is given
here names SPA as the producer: the new country starts with the equipment types of SPA.

What is history and what is not: the divisions on the Ebro, on the Segre and in the Extremadura pocket are from the
pages named in scout_spain.md, section 2. For the other sectors the numbers are those of divisions that existed, but the
province is a design choice. Experience, equipment, aircraft, stocks and production are design values. The aircraft are
two totals (about 400 and 200) shared out by type.
"""
from __future__ import annotations

from dataclasses import dataclass

if __package__:
    from .start1938_oob import (
        BATTALION_TECH, WEAPON_TECH, Fleet, Line, Ship, TaskForce, Template, Unit, _block, _render_fleet,
        _render_template, _render_unit, columns, equipment_tech, read_template, support,
    )
else:
    from start1938_oob import (
        BATTALION_TECH, WEAPON_TECH, Fleet, Line, Ship, TaskForce, Template, Unit, _block, _render_fleet,
        _render_template, _render_unit, columns, equipment_tech, read_template, support,
    )

OWNER = "SPA"
SPN_LINE = "División Nacional"
SPN_CAVALRY = "División de Caballería"
SPA_LINE = "División del Ejército Popular"
BLACKSHIRTS = "Divisione CC.NN."
MOTORIZED = "Divisione Motorizzata"
ARROWS = "División Flechas"
# It goes home in October 1938. The event deletes the template with its units, so no other division may use it.
WITHDRAWN = "Divisione CC.NN. «XXIII Marzo»"

# Spain keeps the industry of its state files; ruling 22 of the plan sets no totals for it.
FACTORIES: dict[str, dict[int, tuple[int, int, int]]] = {}


@dataclass(frozen=True)
class Wing:
    state: int
    equipment: str
    amount: int
    owner: str = OWNER


@dataclass(frozen=True)
class Army:
    title: str
    templates: tuple[Template, ...]
    units: tuple[Unit, ...]
    fleets: tuple[Fleet, ...] = ()
    wings: tuple[Wing, ...] = ()
    stockpile: tuple[tuple[str, int], ...] = ()
    lines: tuple[Line, ...] = ()


# ----------------------------------------------------------------------------------------- Nationalists
# Province, sector, numbers, experience, equipment. Plain numbers become "51.ª División".
SPN_FRONT: tuple[tuple[int, str, tuple[int | str, ...], float, float], ...] = (
    (3954, "Ebro: Cuerpo de Ejército del Maestrazgo",
     ("1.ª División de Navarra", "4.ª División de Navarra", 13, 74, 84, 82), 0.35, 0.85),
    (3909, "Ebro: Cuerpo de Ejército Marroquí", (40, 50, 105, 102), 0.35, 0.85),
    (3873, "Desembocadura del Ebro", (152,), 0.25, 0.85),
    (790, "Reserva del Ebro", (150, "5.ª División de Navarra"), 0.25, 0.80),
    (872, "Segre", (51, 53), 0.20, 0.80),
    (897, "Segre", (62,), 0.20, 0.80),
    (15362, "Noguera Pallaresa", (63,), 0.20, 0.80),
    (6817, "Levante", (55, 83, 108), 0.20, 0.80),
    (871, "Levante", (15, 81), 0.20, 0.80),
    (9812, "Levante", (85,), 0.20, 0.80),
    (9933, "Guadalajara", (75,), 0.15, 0.75),
    (14963, "Guadalajara", (73,), 0.15, 0.75),
    (977, "Sierra de Guadarrama", (72,), 0.15, 0.75),
    (939, "Sierra de Guadarrama", (71,), 0.15, 0.75),
    (14961, "Madrid", (16, 20), 0.15, 0.75),
    (3938, "Tajo", (14,), 0.15, 0.75),
    (11820, "Tajo", (107,), 0.15, 0.75),
    (985, "Extremadura", (19,), 0.18, 0.75),
    (3930, "Extremadura", (11, 21), 0.18, 0.75),
    (809, "Extremadura", (112,), 0.18, 0.75),
    (879, "Córdoba", (22, 122), 0.18, 0.75),
    (875, "Córdoba", (34,), 0.18, 0.75),
    (1176, "Granada", (32,), 0.12, 0.70),
    (1090, "Granada", (31,), 0.12, 0.70),
    (10063, "Granada", (33,), 0.12, 0.70),
    (9793, "Baleares", ("Guarnición de Mallorca",), 0.10, 0.70),
)
# Honorary names as in SPN_CIV_01 (names_divisions/SPA_names_divisions.txt).
HONORARY = {13: "«La Mano Negra»", 53: "«Soria»", 74: "«La Leona»", 75: "«Ávila»"}

# ------------------------------------------------------------------------------------------- Republic
SPA_FRONT: tuple[tuple[int, str, tuple[int | str, ...], float, float], ...] = (
    (6966, "Ejército del Ebro, cabeza de puente", (11, 35, 43, 45, 46), 0.30, 0.55),
    (6836, "Ejército del Ebro, orilla izquierda", (3, 16, 42, 44), 0.25, 0.50),
    (9797, "Ejército del Este", (26, 30), 0.15, 0.45),
    (15361, "Ejército del Este", (31,), 0.15, 0.45),
    (6812, "Reserva en Cataluña", (27,), 0.20, 0.45),
    (9896, "Ejército de Levante, línea XYZ", (25, 39, 40, 47, 70), 0.20, 0.50),
    (3799, "Ejército de Levante", (52, 64), 0.15, 0.45),
    (11870, "Ejército de Levante", (28,), 0.15, 0.45),
    (9785, "Ejército del Centro", (12,), 0.12, 0.45),
    (6993, "Ejército del Centro", (14,), 0.12, 0.45),
    (9767, "Ejército del Centro, Madrid", (4, 7, 8), 0.20, 0.50),
    (14962, "Ejército del Centro", (1,), 0.12, 0.45),
    (3858, "Ejército del Centro", (13,), 0.12, 0.45),
    (858, "Ejército de Extremadura", (36,), 0.12, 0.45),
    (10111, "Ejército de Andalucía", (21,), 0.10, 0.40),
    (11956, "Ejército de Andalucía", (20,), 0.10, 0.40),
    (747, "Ejército de Andalucía", (23,), 0.10, 0.40),
)
# These provinces belong to states of the Nationalists; the start effect gives the Republic control of them.
SPA_SOUTH: tuple[tuple[int, str, tuple[int | str, ...], float, float], ...] = (
    (6948, "Ejército de Extremadura", (29,), 0.10, 0.40),
    (3810, "Ejército de Extremadura", (38, 63), 0.10, 0.40),
    (3871, "Ejército de Andalucía", (51,), 0.10, 0.40),
    (9845, "Menorca", ("Guarnición de Mahón",), 0.10, 0.40),
)


def _line(front: tuple, template: str) -> tuple[Unit, ...]:
    def name(number: int | str) -> str:
        if isinstance(number, str):
            return number
        honorary = HONORARY.get(number) if template == SPN_LINE else None
        return f"{number}.ª División" + (f" {honorary}" if honorary else "")

    return tuple(
        Unit(template, province, experience, equipment, name=name(number), note=sector)
        for province, sector, numbers, experience, equipment in front
        for number in numbers
    )


def _arrows_template() -> Template:
    """SPN_Flechas.txt puts two battalions on one slot; the third one moves down."""
    old = read_template("SPN_Flechas", ARROWS)
    kinds = [tuple(s.kind for s in old.regiments if s.x == x) for x in sorted({s.x for s in old.regiments})]
    return Template(old.name, None, columns(*kinds), old.support, True)


def nationalists() -> Army:
    blackshirts = read_template("SPN_CTV", BLACKSHIRTS)
    cavalry = read_template("SPN_Civil_War", SPN_CAVALRY)
    italians = "Corpo Truppe Volontarie, reserva"
    return Army(
        "the Nationalists (SPN)",
        (
            Template(SPN_LINE, "SPN_CIV_01", columns(("light_infantry",) * 4, ("light_infantry",) * 4,
                                                     ("artillery_battalion_light",)),
                     support("engineer", "recon", "signal_company")),
            cavalry,
            Template(WITHDRAWN, None, blackshirts.regiments, blackshirts.support, True),
            read_template("SPN_CTV", MOTORIZED),
            _arrows_template(),
        ),
        (
            *_line(SPN_FRONT, SPN_LINE),
            Unit(SPN_CAVALRY, 3816, 0.18, 0.75, name="1.ª División de Caballería", note="Caballería"),
            Unit(SPN_CAVALRY, 3930, 0.18, 0.75, name="2.ª División de Caballería", note="Caballería"),
            Unit(MOTORIZED, 3816, 0.30, 0.85, name="Divisione «Littorio»", note=italians),
            Unit(WITHDRAWN, 3816, 0.30, 0.85, name="Divisione «XXIII Marzo»", note=italians),
            Unit(ARROWS, 3816, 0.30, 0.85, name="División Flechas Negras", note=italians),
            Unit(ARROWS, 3816, 0.30, 0.85, name="División Flechas Azules", note=italians),
        ),
        fleets=(Fleet("Flota Nacional", 4195, (
            TaskForce("División de Cruceros", 9793, (
                Ship("Canarias", "heavy_cruiser", "CA_equipment_1922"),
                Ship("Almirante Cervera", "light_cruiser", "CL_equipment_1922"),
                Ship("Navarra", "light_cruiser", "CL_equipment_1912"),
            )),
            # Ceuta, Melilla, Huesca, Teruel and the two submarines were bought from Italy in 1937.
            TaskForce("Flotilla de Destructores", 9793, (
                Ship("Velasco", "destroyer", "DD_equipment_1922"),
                Ship("Císcar", "destroyer", "DD_equipment_1933"),
                Ship("Ceuta", "destroyer", "DD_equipment_1916"),
                Ship("Melilla", "destroyer", "DD_equipment_1916"),
                Ship("Huesca", "destroyer", "DD_equipment_1912"),
                Ship("Teruel", "destroyer", "DD_equipment_1912"),
            )),
            TaskForce("Flotilla de Submarinos", 4195, (
                Ship("General Mola", "submarine", "SS_equipment_1922"),
                Ship("General Sanjurjo", "submarine", "SS_equipment_1922"),
            )),
        )),),
        wings=(
            Wing(166, "Fighter_equipment_1933", 100), Wing(166, "Tactical_Bomber_equipment_1933", 60),
            Wing(166, "Attacker_equipment_1933", 40),
            # The Condor Legion
            Wing(166, "Fighter_equipment_1936", 45, "GER"), Wing(166, "Tactical_Bomber_equipment_1936", 40, "GER"),
            Wing(169, "Fighter_equipment_1933", 50),
            # The Italian bombers on Mallorca
            Wing(177, "Tactical_Bomber_equipment_1933", 40, "ITA"), Wing(177, "Naval_Bomber_equipment_1925", 25),
        ),
        stockpile=(
            ("Small_Arms_equipment_1935", 6000), ("Support_equipment_1", 200), ("Artillery_equipment_1935", 80),
            ("Motorized_equipment_1932", 400), ("Train_equipment_1", 30), ("convoy_1", 100),
        ),
        lines=(
            Line("Small_Arms_equipment_1935", 1), Line("Artillery_equipment_1935", 1), Line("Support_equipment_1", 1),
        ),
    )


def republic() -> Army:
    return Army(
        "the Republic (SPA)",
        (
            Template(SPA_LINE, None, columns(("infantry",) * 3, ("infantry",) * 3, ("artillery_battalion_light",)),
                     support("engineer", "recon")),
        ),
        _line(SPA_FRONT, SPA_LINE),
        fleets=(Fleet("Flota Republicana", 10024, (
            TaskForce("Flota de Cartagena", 10024, (
                Ship("Libertad", "light_cruiser", "CL_equipment_1922"),
                Ship("Miguel de Cervantes", "light_cruiser", "CL_equipment_1922"),
                Ship("Méndez Núñez", "light_cruiser", "CL_equipment_1912"),
                *(Ship(name, "destroyer", "DD_equipment_1933") for name in (
                    "Sánchez Barcáiztegui", "Lepanto", "Churruca", "Alcalá Galiano", "Almirante Valdés",
                    "Almirante Antequera", "Almirante Miranda", "Escaño", "Gravina", "Jorge Juan", "Ulloa")),
                *(Ship(name, "destroyer", "DD_equipment_1922") for name in ("Alsedo", "Lazaga")),
            )),
            TaskForce("Flotilla de Submarinos", 10024, (
                Ship("B-2", "submarine", "SS_equipment_1916"),
                *(Ship(name, "submarine", "SS_equipment_1922") for name in ("C-1", "C-2", "C-4")),
            )),
        )),),
        wings=(
            Wing(165, "Fighter_equipment_1933", 70), Wing(165, "Tactical_Bomber_equipment_1933", 25),
            Wing(167, "Fighter_equipment_1933", 50), Wing(167, "Tactical_Bomber_equipment_1933", 25),
            Wing(168, "Tactical_Bomber_equipment_1933", 15), Wing(41, "Fighter_equipment_1933", 15),
        ),
        stockpile=(
            ("Small_Arms_equipment_1935", 3000), ("Support_equipment_1", 100), ("Artillery_equipment_1935", 30),
        ),
        lines=(Line("Small_Arms_equipment_1935", 1), Line("Artillery_equipment_1935", 1)),
    )


def republic_south() -> Army:
    return Army("the Republic (SPA), provinces in Nationalist states", (), _line(SPA_SOUTH, SPA_LINE))


def armies() -> dict[str, Army]:
    return {
        "DHGE_1938_SPA": republic(),
        "DHGE_1938_SPA_south": republic_south(),
        "DHGE_1938_SPN": nationalists(),
    }


def required_techs() -> dict[str, set[str]]:
    """Technologies per producer. The new country has those of SPA; CRO_BlackLegion is given to it by the start effect."""
    out: dict[str, set[str]] = {}
    for army in armies().values():
        kinds = {s.kind for t in army.templates for s in t.regiments + t.support}
        used = {s.equipment for f in army.fleets for t in f.task_forces for s in t.ships}
        used |= {equipment for equipment, _ in army.stockpile if equipment not in ("convoy_1", "Train_equipment_1")}
        used |= {line.equipment for line in army.lines}
        out.setdefault(OWNER, set()).update(
            {equipment_tech(e) for e in used},
            {BATTALION_TECH[k] for k in kinds if k in BATTALION_TECH and k != "SS_infantry"},
            {WEAPON_TECH[k] for k in kinds if k in WEAPON_TECH},
        )
        for wing in army.wings:
            out.setdefault(wing.owner, set()).add(equipment_tech(wing.equipment))
    return out


def _render(army: Army) -> str:
    lines = [f"# Generated by tools/build_1938_bookmark.py from tools/start1938_oob_spain.py: {army.title} on 28 September 1938."]
    for template in army.templates:
        lines += _render_template(template)
    body: list[str] = []
    note = ""
    for unit in army.units:
        if unit.note != note:
            note = unit.note
            body.append(f"# {note}")
        body += _render_unit(unit, OWNER)
    for fleet in army.fleets:
        body += _render_fleet(fleet, OWNER)
    lines += _block("units", body)
    if army.wings:
        lines += _block("air_wings", [
            line
            for state in dict.fromkeys(w.state for w in army.wings)
            for line in _block(str(state), [
                f'{w.equipment} = {{ owner = "{w.owner}" amount = {w.amount} }}' for w in army.wings if w.state == state])
        ])
    effects = [f"add_equipment_to_stockpile = {{ type = {equipment} amount = {amount} producer = {OWNER} }}"
               for equipment, amount in army.stockpile]
    for line in army.lines:
        effects += _block("add_equipment_production", [
            *_block("equipment", [f"type = {line.equipment}", f'creator = "{OWNER}"']),
            f"requested_factories = {line.factories}", f"progress = {line.progress:.2f}", "efficiency = 100"])
    if effects:
        lines += _block("instant_effect", effects)
    return "\n".join(lines) + "\n"


def unit_files() -> dict[str, str]:
    """File stem -> full text of mod/history/units/<stem>.txt."""
    return {stem: _render(army) for stem, army in armies().items()}
