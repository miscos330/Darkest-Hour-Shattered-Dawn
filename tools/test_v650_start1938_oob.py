"""1938 start: armies, air forces and navies of Germany, Czechoslovakia and Poland (tools/start1938_oob.py)."""
from __future__ import annotations

from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import start1938_oob as oob
from _paths import STANDALONE_DIR, skip_unless_assets
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text
from start1938_countries import country_bodies
from start1938_states import owner_1938

BERLIN, POTSDAM, LANDSBERG = 6521, 3499, 6236
DATE = re.compile(r"\d{4}\.\d+\.\d+(\.\d+)?")
TARGETS = {"GER": (62, 678), "CZE": (41, 463), "POL": (42, 408)}
AIRCRAFT_IN_WINGS = {"GER": 1500, "CZE": 500, "POL": 300}
AIRCRAFT = {"GER": 1950, "CZE": 580, "POL": 300}  # wings and stockpile
FACTORIES = {"GER": (90, 15), "CZE": (20, 0), "POL": (16, 2)}  # military, dockyards
SS_TEMPLATES = {oob.PLOT_TEMPLATES["leibstandarte"], "SS-Verfügungstruppe", "SS-Totenkopfstandarte"}


@lru_cache(maxsize=None)
def forces():
    return oob.forces()


@lru_cache(maxsize=None)
def states():
    """State id -> (owner in 1938, provinces, state buildings, province -> buildings)."""
    out = {}
    for path in (STANDALONE_DIR / "history" / "states").glob("*.txt"):
        for state in get_nodes(parse_file(path), "state"):
            fields = children_of(state)
            history = get_nodes(fields, "history")
            if not history:
                continue
            sid = int(first_scalar(fields, "id"))
            past = children_of(history[0])
            owner = first_scalar(past, "owner")
            if owner is None:
                continue
            buildings, local = {}, {}
            for block in get_nodes(past, "buildings"):
                for node in children_of(block):
                    if isinstance(node.value, list):
                        local[int(node.key)] = {n.key: int(n.value) for n in node.value if isinstance(n.value, str)}
                    else:
                        buildings[node.key] = int(node.value)
            provinces = {int(n.value if n.key is None else n.key) for n in children_of(get_nodes(fields, "provinces")[0])}
            out[sid] = (owner_1938(sid, owner), provinces, buildings, local)
    return out


@lru_cache(maxsize=None)
def land_provinces():
    rows = (line.split(";") for line in (STANDALONE_DIR / "map" / "definition.csv").read_text("latin-1").splitlines())
    return {int(row[0]) for row in rows if len(row) > 4 and row[4] == "land"}


def ids(folder, outer):
    return {node.key
            for path in (STANDALONE_DIR / "common" / folder).glob("*.txt")
            for block in get_nodes(parse_file(path), outer)
            for node in children_of(block) if isinstance(node.value, list)}


def blocks(nodes, key):
    return [children_of(n) for n in get_nodes(nodes, key)]


def text(nodes, key):
    """Value of a field without quotes, "" if it is missing."""
    return first_scalar(nodes, key, "")


def slots(template, key):
    return [(n.key, int(text(children_of(n), "x")), int(text(children_of(n), "y")))
            for block in blocks(template, key) for n in block]


def plain(data):
    return [(s.kind, s.x, s.y) for s in data]


def read_unit(division):
    """One written division in the order of test_units_are_written."""
    numbered = blocks(division, "division_name")
    officers = blocks(division, "officer")
    officer = None
    if officers:
        army = blocks(blocks(officers[0], "portraits")[0], "army")[0]
        officer = (text(officers[0], "name"), text(army, "large"))
    return (
        text(division, "division_template"), int(text(division, "location")),
        int(text(numbered[0], "name_order")) if numbered else None, first_scalar(division, "name"),
        float(text(division, "start_experience_factor")), float(text(division, "start_equipment_factor")),
        [(n.key, text(children_of(n), "owner")) for block in blocks(division, "force_equipment_variants") for n in block],
        officer)


def granted_by_start(nodes):
    """Technologies a history file grants up to 28 September 1938; the blocks of later dates do not count."""
    out = set()
    for node in nodes:
        if node.key == "set_technology":
            out |= {n.key for n in children_of(node)}
        elif not (node.key and DATE.fullmatch(node.key) and date(*map(int, node.key.split(".")[:3])) > oob.START):
            out |= granted_by_start(children_of(node))
    return out


class CompositionTests(unittest.TestCase):
    def test_unit_and_battalion_totals(self):
        for tag, (units, battalions) in TARGETS.items():
            with self.subTest(tag):
                self.assertAlmostEqual(len(forces()[tag].units), units, delta=units * 0.05)
                self.assertAlmostEqual(forces()[tag].battalions, battalions, delta=battalions * 0.05)

    def test_every_unit_has_a_template_and_every_template_a_unit(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                names = [t.name for t in force.templates]
                self.assertEqual(len(names), len(set(names)))
                spare = {oob.EVENT_TEMPLATES[tag]} if tag in oob.EVENT_TEMPLATES else set()
                self.assertEqual(set(names) - {u.template for u in force.units}, spare)
                self.assertLessEqual({u.template for u in force.units}, set(names))

    def test_slots_do_not_overlap(self):
        for force in forces().values():
            for template in force.templates:
                with self.subTest(template.name):
                    for slots in (template.regiments, template.support):
                        self.assertEqual(len({(s.x, s.y) for s in slots}), len(slots))
                        self.assertTrue(all(0 <= s.x < 5 and 0 <= s.y < 5 for s in slots))

    def test_no_duplicate_names(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                groups = {t.name: t.group for t in force.templates}
                numbered = Counter((groups[u.template], u.number) for u in force.units if u.number is not None)
                named = Counter(u.name for u in force.units if u.number is None)
                ships = Counter(s.name for f in force.fleets for t in f.task_forces for s in t.ships)
                for counter in (numbered, named, ships):
                    self.assertEqual([k for k, n in counter.items() if n > 1], [])
                self.assertNotIn(None, named)
                self.assertFalse([k for k in numbered if k[0] is None], "a number needs a name list")

    def test_factors_are_fractions(self):
        for force in forces().values():
            for unit in force.units:
                self.assertTrue(0 <= unit.experience <= 1 and 0 < unit.equipment <= 1, unit)

    def test_aircraft_and_factories(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                self.assertEqual(sum(amount for _, _, amount in force.wings), AIRCRAFT_IN_WINGS[tag])
                military = sum(line.factories for line in force.lines if line.amount is None)
                docks = sum(line.factories for line in force.lines if line.amount is not None)
                self.assertEqual((military, docks), FACTORIES[tag])
                self.assertTrue(all(0 <= line.progress < 1 for line in force.lines))


class UnitFileTests(unittest.TestCase):
    """The text the builder writes has to say what the data says."""

    def setUp(self):
        self.files = {stem: parse_text(content) for stem, content in oob.unit_files().items()}

    def units(self, tag):
        return children_of(get_nodes(self.files[f"DHGE_1938_{tag}"], "units")[0])

    def test_names_and_repeatability(self):
        self.assertEqual(set(self.files), {"DHGE_1938_GER", "DHGE_1938_CZE", "DHGE_1938_POL"})
        self.assertEqual(oob.unit_files(), oob.unit_files())

    def test_templates_are_written(self):
        for tag, force in forces().items():
            written = [children_of(n) for n in get_nodes(self.files[f"DHGE_1938_{tag}"], "division_template")]
            with self.subTest(tag):
                self.assertEqual(
                    [(text(t, "name"), text(t, "division_names_group"), slots(t, "regiments"), slots(t, "support"),
                      text(t, "is_locked"), text(t, "priority")) for t in written],
                    [(t.name, t.group or "", plain(t.regiments), plain(t.support), "yes" if t.locked else "",
                      "" if t.priority is None else str(t.priority)) for t in force.templates])

    def test_units_are_written(self):
        for tag, force in forces().items():
            written = [children_of(n) for n in get_nodes(self.units(tag), "division")]
            with self.subTest(tag):
                self.assertEqual([read_unit(d) for d in written], [
                    (u.template, u.location, u.number, None if u.number is not None else u.name, u.experience, u.equipment,
                     [(v, tag) for v in u.variants], u.officer) for u in force.units])

    def test_fleets_are_written(self):
        for tag, force in forces().items():
            written = [
                (text(fleet, "name"), text(fleet, "naval_base"), text(group, "name"), text(group, "location"),
                 text(ship, "name"), text(ship, "definition"), kind.key, text(children_of(kind), "owner"),
                 text(children_of(kind), "amount"))
                for fleet in blocks(self.units(tag), "fleet") for group in blocks(fleet, "task_force")
                for ship in blocks(group, "ship") for kind in children_of(get_nodes(ship, "equipment")[0])]
            with self.subTest(tag):
                self.assertEqual(written, [
                    (f.name, str(f.base), t.name, str(t.base), s.name, s.definition, s.equipment, tag, "1")
                    for f in force.fleets for t in f.task_forces for s in t.ships])

    def test_wings_stockpiles_and_lines_are_written(self):
        for tag, force in forces().items():
            nodes = self.files[f"DHGE_1938_{tag}"]
            effects = children_of(get_nodes(nodes, "instant_effect")[0])
            with self.subTest(tag):
                self.assertEqual({n.key for n in nodes}, {"division_template", "units", "air_wings", "instant_effect"})
                self.assertEqual({n.key for n in effects}, {"add_equipment_to_stockpile", "add_equipment_production"})
                self.assertEqual(
                    Counter((int(state.key), kind.key, text(children_of(kind), "owner"), int(text(children_of(kind), "amount")))
                            for state in children_of(get_nodes(nodes, "air_wings")[0]) for kind in children_of(state)),
                    Counter((state, equipment, tag, amount) for state, equipment, amount in force.wings))
                self.assertEqual(
                    [(text(e, "type"), int(text(e, "amount")), text(e, "producer"))
                     for e in blocks(effects, "add_equipment_to_stockpile")],
                    [(equipment, amount, tag) for equipment, amount in force.stockpile.items()])
                self.assertEqual(
                    [(*(text(blocks(e, "equipment")[0], key) for key in ("type", "creator")),
                      int(text(e, "requested_factories")), float(text(e, "progress")), text(e, "amount"),
                      text(e, "efficiency")) for e in blocks(effects, "add_equipment_production")],
                    [(line.equipment, tag, line.factories, line.progress, str(line.amount or ""),
                      "" if line.amount else str(force.efficiency)) for line in force.lines])

    def test_an_air_wing_state_names_each_type_once(self):
        # A second block with the same key would replace the first.
        for tag, force in forces().items():
            kinds = Counter((state, equipment) for state, equipment, _ in force.wings)
            self.assertEqual([k for k, n in kinds.items() if n > 1], [], tag)


class StockpileTests(unittest.TestCase):
    def test_wings_and_stockpile_add_up_to_the_air_force(self):
        aircraft = ("Fighter", "Attacker", "Tactical_Bomber", "Naval_Bomber")
        for tag, force in forces().items():
            stored = sum(n for kind, n in force.stockpile.items() if kind.startswith(aircraft))
            self.assertEqual(sum(n for _, _, n in force.wings) + stored, AIRCRAFT[tag], tag)

    def test_amounts_are_positive(self):
        for force in forces().values():
            self.assertTrue(force.stockpile and all(n > 0 for n in force.stockpile.values()))


@skip_unless_assets(standalone=True)
class TechnologyTests(unittest.TestCase):
    def test_every_country_has_the_technologies_its_units_need(self):
        bodies = country_bodies()
        for tag, needed in oob.required_techs().items():
            path = next((STANDALONE_DIR / "history/countries").glob(f"{tag} *.txt"))
            known = set()
            for nodes in (parse_file(path), parse_text(bodies[tag])):
                known |= granted_by_start(nodes)
            with self.subTest(tag):
                self.assertEqual(needed - known, set())
                self.assertEqual(needed - ids("technologies", "technologies"), set())


class GermanTests(unittest.TestCase):
    def setUp(self):
        self.units = forces()["GER"].units

    def places(self, template):
        return [u.location for u in self.units if u.template == template]

    def test_plot_units(self):
        plot = oob.PLOT_TEMPLATES
        self.assertEqual(self.places(plot["potsdam"]), [POTSDAM])
        self.assertEqual(self.places(plot["landsberg"]), [LANDSBERG])
        self.assertEqual(len(self.places(plot["light_1"])), 1)
        self.assertEqual(len(self.places(plot["leibstandarte"])), 1)

    def test_third_division_lacks_the_landsberg_regiment(self):
        force = forces()["GER"]
        third = next(u for u in self.units if u.number == 3 and force.template(u.template).group == "GER_INF_01")
        full = force.template("Infanterie-Division 1938").battalions
        regiment = force.template(oob.PLOT_TEMPLATES["landsberg"]).battalions
        self.assertEqual(force.template(third.template).battalions + regiment, full)

    def test_no_army_unit_in_berlin(self):
        self.assertLessEqual({u.template for u in self.units if u.location == BERLIN}, SS_TEMPLATES | {"Regiment General Göring"})

    def test_the_third_light_division_does_not_exist_yet(self):
        light = [u for u in self.units if "eichte Division" in u.template]
        self.assertEqual([u.number for u in light], [6, None, 9])

    def test_monthly_cleanup_cannot_disband_the_infantry(self):
        # DH_on_monthly.txt deletes this template with all its units for an AI Germany.
        self.assertNotIn("Infanterie-Division", {t.name for t in forces()["GER"].templates})

    def test_fleet_holds_only_ships_in_commission(self):
        ships = {s.name for f in forces()["GER"].fleets for t in f.task_forces for s in t.ships}
        self.assertFalse(ships & {"Hessen", "Elsass", "Scharnhorst", "Admiral Hipper", "Z 11", "Z 12", "Z 13", "Z 18", "U-38"})
        self.assertLessEqual({"Gneisenau", "Deutschland", "Admiral Scheer", "Admiral Graf Spee", "Z 10", "Z 17"}, ships)


class CzechTests(unittest.TestCase):
    def setUp(self):
        self.units = forces()["CZE"].units

    def test_order_of_battle_of_30_september(self):
        numbers = {t.name: sorted(u.number for u in self.units if u.template == t.name and u.number is not None)
                   for t in forces()["CZE"].templates}
        self.assertEqual(numbers["Pěší divise 1938"], list(range(2, 23)))
        self.assertEqual(numbers["Rychlá divise"], [1, 2, 3, 4])
        self.assertEqual(numbers["Hraniční skupina"], [1, 2, 3, 4])
        self.assertEqual({u.name for u in self.units if u.template == "Hraniční oblast"},
                         {f"Hraniční oblast {n}" for n in range(31, 43)})

    def test_peacetime_divisions_are_better_than_raised_ones(self):
        infantry = {u.number: (u.experience, u.equipment) for u in self.units if u.template == "Pěší divise 1938"}
        self.assertGreater(infantry[2], infantry[18])
        self.assertEqual({n for n, value in infantry.items() if value == infantry[18]}, {13, 18, 19, 20, 21, 22})


class PolishTests(unittest.TestCase):
    def test_teschen_group(self):
        units = forces()["POL"].units
        at = {(u.template, u.number) for u in units if u.location == oob.BIELSKO}
        self.assertEqual(at, {(oob.POLISH_INFANTRY, 4), (oob.POLISH_MOUNTAIN, 21), (oob.POLISH_CAVALRY, 7)})
        self.assertIn((oob.POLISH_INFANTRY, 23), {(u.template, u.number) for u in units if u.location == oob.KATOWICE})

    def test_ships_commissioned_later_are_absent(self):
        ships = {s.name for f in forces()["POL"].fleets for t in f.task_forces for s in t.ships}
        self.assertFalse(ships & {"ORP Orzeł", "ORP Sęp"})


@skip_unless_assets(standalone=True)
class MapAndDefinitionTests(unittest.TestCase):
    def test_units_stand_on_land_the_country_owns(self):
        for tag, force in forces().items():
            owned = {p for owner, provinces, _, _ in states().values() if owner == tag for p in provinces}
            for unit in force.units:
                with self.subTest(tag=tag, province=unit.location):
                    self.assertIn(unit.location, owned)
                    self.assertIn(unit.location, land_provinces())

    def test_wings_have_an_owned_airfield_with_room(self):
        for tag, force in forces().items():
            planes = Counter()
            for sid, _, amount in force.wings:
                planes[sid] += amount
            for sid, amount in planes.items():
                with self.subTest(tag=tag, state=sid):
                    owner, _, buildings, _ = states()[sid]
                    self.assertEqual(owner, tag)
                    self.assertLessEqual(amount, 200 * buildings.get("air_base", 0))

    def test_fleets_lie_in_owned_naval_bases(self):
        for tag, force in forces().items():
            bases = {p for owner, _, _, local in states().values() if owner == tag
                     for p, buildings in local.items() if buildings.get("naval_base")}
            for fleet in force.fleets:
                for base in (fleet.base, *(t.base for t in fleet.task_forces)):
                    with self.subTest(tag=tag, province=base):
                        self.assertIn(base, bases)

    def test_equipment_and_battalions_exist(self):
        equipment = ids("units/equipment", "equipments")
        battalions = ids("units", "sub_units")
        for tag, force in forces().items():
            with self.subTest(tag):
                used = ({s.equipment for f in force.fleets for t in f.task_forces for s in t.ships}
                        | {e for _, e, _ in force.wings} | {line.equipment for line in force.lines}
                        | {v for u in force.units for v in u.variants} | set(force.stockpile))
                self.assertEqual(used - equipment, set())
                kinds = ({s.kind for t in force.templates for s in t.regiments + t.support}
                         | {s.definition for f in force.fleets for t in f.task_forces for s in t.ships})
                self.assertEqual(kinds - battalions, set())

    def test_a_template_column_holds_one_group(self):
        groups = {node.key: first_scalar(children_of(node), "group")
                  for path in (STANDALONE_DIR / "common/units").glob("*.txt")
                  for block in get_nodes(parse_file(path), "sub_units")
                  for node in children_of(block) if isinstance(node.value, list)}
        for tag, force in forces().items():
            for template in force.templates:
                with self.subTest(tag=tag, template=template.name):
                    used = {(s.x, groups[s.kind]) for s in template.regiments}
                    self.assertEqual(len(used), len({x for x, _ in used}))

    def test_numbers_are_in_the_name_lists(self):
        lists = {}
        for path in (STANDALONE_DIR / "common/units/names_divisions").glob("*.txt"):
            for group in parse_file(path):
                if isinstance(group.value, list):
                    ordered = get_nodes(group.value, "ordered")
                    lists[group.key] = {int(n.key) for n in children_of(ordered[0])} if ordered else set()
        for tag, force in forces().items():
            for unit in force.units:
                if unit.number is not None:
                    with self.subTest(tag=tag, unit=(unit.template, unit.number)):
                        self.assertIn(unit.number, lists[force.template(unit.template).group])


if __name__ == "__main__":
    unittest.main()
