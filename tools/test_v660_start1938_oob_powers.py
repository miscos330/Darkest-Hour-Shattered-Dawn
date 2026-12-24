"""1938 start: forces, technologies and factories of the other powers (tools/start1938_oob_powers.py)."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as builder
import start1938_oob as oob
import start1938_oob_powers as powers
from _paths import skip_unless_assets
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes
from start1938_countries import country_bodies, startup_focuses
from test_v650_start1938_countries import merged, techs
from test_v650_start1938_oob import granted_by_start, states

TARGETS = {  # divisions, battalions, ships, aircraft in wings
    "ENG": (26, 179, 257, 1500), "NZL": (3, 42, 2, 10), "FRA": (54, 717, 65, 900), "ITA": (45, 529, 181, 1040), "SOV": (127, 1441, 83, 2500),
    "USA": (23, 188, 221, 1050), "HUN": (17, 119, 0, 90), "BOL": (5, 20, 0, 0), "SIA": (5, 55, 3, 60), "AOI": (5, 73, 8, 60),
}
# Batch 6 hands these states over in start1938_states.py; written out here so the test holds before and after that.
HANDED_OVER = {
    **dict.fromkeys((271, 875, 876, 877, 878, 879, 880, 1063, 1431, 1432, 1433, 1434, 1435, 1661, 1662,
                     550, 1049, 1050, 559, 1042, 1043, 1045, 1046), "AOI"),
    **dict.fromkeys((288, 640, 906, 1307, *range(1531, 1541), 1542, 1592, 1603), "BRM"),
    803: "HAT", 688: "PAR",
}
AIRCRAFT_PER_LEVEL = 200
REGIMENT_COLUMNS, SUPPORT_COLUMNS = 5, 2
NEW_TEMPLATES = {"Mobile Division 1938", "Division d'Infanterie Motorisée 1938", "Division Légère Mécanique 1938",
                 powers.TANK_CORPS, powers.TANK_BRIGADE, powers.HEAVY_BRIGADE, "Gépkocsizó dandár"}


@lru_cache(maxsize=None)
def forces():
    return powers.forces()


@lru_cache(maxsize=None)
def files():
    return powers.unit_files()


@lru_cache(maxsize=None)
def world():
    out = builder.World()
    out.owners = {**out.owners, **{sid: tag for sid, tag in HANDED_OVER.items() if sid in out.owners}}
    return out


@lru_cache(maxsize=None)
def known_techs(tag):
    """What the country knows in 1933; the 1938 block is cut out, since it will hold the lists of this module."""
    path = next(p for p in merged("history/countries") if p.name.startswith(tag))
    return frozenset(granted_by_start(parse_text(builder.strip_1938_block(builder.to_lf(builder.read_file(path))))))


def all_techs(tag):
    return known_techs(tag) | set(powers.technologies(tag))


@lru_cache(maxsize=None)
def arsenal():
    """archetype -> equipment, equipment -> technologies, battalion -> (open from the start, needs), battalion -> technologies."""
    of_archetype, makes, battalions, opens = defaultdict(set), defaultdict(set), {}, defaultdict(set)
    for path in merged("common/units"):
        for block in get_nodes(parse_file(path), "sub_units"):
            for node in children_of(block):
                fields = children_of(node)
                needs = {n.key for part in get_nodes(fields, "need") for n in children_of(part)}
                battalions[node.key] = (first_scalar(fields, "active") != "no", needs)
    for path in merged("common/units/equipment"):
        for block in get_nodes(parse_file(path), "equipments"):
            for node in children_of(block):
                if archetype := first_scalar(children_of(node), "archetype"):
                    of_archetype[archetype].add(node.key)
    for path in merged("common/technologies"):
        for block in get_nodes(parse_file(path), "technologies"):
            for tech in children_of(block):
                for node in walk_nodes(children_of(tech)):
                    target = {"enable_equipments": makes, "enable_subunits": opens}.get(node.key)
                    if target is not None:
                        for item in children_of(node):
                            target[item.key or item.value].add(tech.key)
    return of_archetype, makes, battalions, opens


@lru_cache(maxsize=None)
def name_lists():
    return {g.key: children_of(g) for p in merged("common/units/names_divisions") for g in parse_file(p) if isinstance(g.value, list)}


def is_open(nodes, focuses, any_of=False):
    """Whether the can_use of a name list holds on 28 September 1938; script flags are never set then."""
    results = []
    for node in nodes:
        if node.key == "OR":
            results.append(is_open(children_of(node), focuses, True))
        elif node.key == "AND":
            results.append(is_open(children_of(node), focuses))
        elif node.key == "NOT":
            results.append(not is_open(children_of(node), focuses, True))
        elif node.key == "has_start_date":
            day = tuple(map(int, node.value.split(".")))
            results.append((1938, 9, 28) > day if node.op == ">" else (1938, 9, 28) < day)
        elif node.key == "has_completed_focus":
            results.append(node.value in focuses)
        elif node.key in ("tag", "has_cosmetic_tag", "has_country_flag", "has_tech"):
            results.append(node.key == "tag" and node.value == "HUN")
        elif node.key in ("has_war", "has_civil_war"):
            results.append(node.value == "no")
        else:
            raise AssertionError(f"unknown condition {node.key}")
    return any(results) if any_of else all(results)


def all_ships(power):
    return [s for f in power.fleets for t in f.task_forces for s in t.ships]


def doubled_reserves(tag, divisions):
    """Divisions that the reserve events of the country would bring a second time."""
    later = {(n, p) for stem in powers.RESERVE_FILES[tag] for _, n, p in oob.read_divisions(stem)}
    return [d for d in divisions if (d[1], d[2]) in later]


def crowded(wings):
    aircraft = Counter()
    for state, _, amount in wings:
        aircraft[state] += amount
    return {s: n for s, n in aircraft.items() if n > states()[s][2].get("air_base", 0) * AIRCRAFT_PER_LEVEL}


@skip_unless_assets(standalone=True)
class ArmyTests(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(set(forces()), set(TARGETS))
        for tag, expected in TARGETS.items():
            power = forces()[tag]
            real = (len(power.units), power.battalions, len(all_ships(power)), sum(w[2] for w in power.wings))
            self.assertEqual(real, expected, tag)

    def test_builder_accepts_every_file(self):
        self.assertEqual(set(files()), {f"DHGE_1938_{tag}" for tag in (*TARGETS, "ETH")})
        relations = builder.Diplomacy(world(), country_bodies())
        for stem, text in files().items():
            self.assertEqual(list(builder.unit_problems(world(), stem, stem[-3:], text, relations)), [], stem)

    def test_builder_refuses_foreign_soil(self):
        chaco = files()["DHGE_1938_BOL"].replace("location = 5229", "location = 14521")
        self.assertTrue(list(builder.unit_problems(world(), "DHGE_1938_BOL", "BOL", chaco, builder.Diplomacy(world(), {}))))

    def test_ethiopia_brings_nothing(self):
        nodes = parse_text(files()["DHGE_1938_ETH"])
        self.assertEqual([(n.key, n.value) for n in nodes], [("units", [])])

    def test_slots(self):
        kinds = {}
        for path in merged("common/units"):
            for block in get_nodes(parse_file(path), "sub_units"):
                kinds |= {n.key: first_scalar(children_of(n), "group") for n in children_of(block)}
        for tag, power in forces().items():
            self.assertEqual(len({t.name for t in power.templates}), len(power.templates), tag)
            self.assertEqual({t.name for t in power.templates}, {u.template for u in power.units}, tag)
            for template in power.templates:
                with self.subTest(tag, template=template.name):
                    for part, width in ((template.regiments, REGIMENT_COLUMNS), (template.support, SUPPORT_COLUMNS)):
                        self.assertEqual(len({(s.x, s.y) for s in part}), len(part))
                        self.assertTrue(all(0 <= s.x < width and 0 <= s.y < 5 for s in part))
                    if template.name in NEW_TEMPLATES:  # some of the older ones mix two groups in a column
                        for column in {s.x for s in template.regiments}:
                            self.assertEqual(len({kinds[s.kind] for s in template.regiments if s.x == column}), 1, column)
        self.assertLessEqual(NEW_TEMPLATES, {t.name for power in forces().values() for t in power.templates})

    def test_no_reserve_division_stands_twice(self):
        for tag in powers.RESERVE_FILES:
            now = [(u.template, u.number, u.location) for u in forces()[tag].units]
            self.assertEqual(doubled_reserves(tag, now), [], tag)
            self.assertTrue(doubled_reserves(tag, oob.read_divisions(f"{tag}_1933")), f"{tag}: the check finds nothing in 1933")

    def test_reserve_files_find_their_templates(self):
        names = {t.name for t in forces()["FRA"].templates}
        for stem in powers.RESERVE_FILES["FRA"]:
            nodes = oob._nodes(stem)
            defined = {first_scalar(children_of(n), "name").strip('"') for n in get_nodes(nodes, "division_template")}
            self.assertLessEqual({t for t, _, _ in oob.read_divisions(stem)}, names | defined, stem)

    def test_templates_scripts_ask_for(self):
        self.assertIn("Infantry Division", {t.name for t in forces()["ENG"].templates})
        self.assertIn("Colonial Brigade", {t.name for t in forces()["ENG"].templates})
        self.assertIn("Vegyesdandár", {t.name for t in forces()["HUN"].templates})
        # The AI script makes its own locked ones only while these two names are free.
        taken = {"Division d'Infanterie Motorisée", "Division Légère Mécanique"}
        self.assertFalse(taken & {t.name for t in forces()["FRA"].templates})

    def test_names(self):
        marked = {tag: set(names) for tag, names in startup_focuses().items()}
        for tag, power in forces().items():
            groups = {t.name: t.group for t in power.templates}
            numbered = Counter((groups[u.template], u.number) for u in power.units if u.number is not None)
            named = Counter(u.name for u in power.units if u.number is None)
            hulls = Counter(s.name for s in all_ships(power))
            for counter in (numbered, named, hulls):
                self.assertEqual([k for k, n in counter.items() if n > 1 or not k], [], tag)
            for group, number in numbered:
                fields = name_lists()[group]
                self.assertIn(str(number), {n.key for b in get_nodes(fields, "ordered") for n in children_of(b)}, f"{tag} {group}")
            for group in {g for g in groups.values() if g}:
                for block in get_nodes(name_lists()[group], "can_use"):
                    self.assertTrue(is_open(children_of(block), marked.get(tag, set())), f"{tag} {group} is closed in 1938")
        self.assertFalse(is_open(children_of(get_nodes(name_lists()["SOV_INF_01"], "can_use")[0]), marked["SOV"]))
        self.assertFalse(is_open(children_of(get_nodes(name_lists()["ITA_DMT_01"], "can_use")[0]), marked["ITA"]))

    def test_a_missing_division_is_an_error(self):
        units = forces()["BOL"].units
        with self.assertRaises(ValueError):
            powers.change(units, "nobody", powers.of("no such template"), equipment=1)
        with self.assertRaises(ValueError):
            powers.remove(units, "nobody", powers.of("no such template"))


@skip_unless_assets(standalone=True)
class SeaAndAirTests(unittest.TestCase):
    def test_bases_exist(self):
        for tag, power in forces().items():
            for base in {b for f in power.fleets for b in (f.base, *(t.base for t in f.task_forces))}:
                buildings = states()[world().state_of[base]][3]
                self.assertGreater(buildings.get(base, {}).get("naval_base", 0), 0, f"{tag} {base}")

    def test_no_ship_serves_two_countries(self):
        flags = Counter(s.name for power in forces().values() for s in all_ships(power))
        self.assertEqual([n for n, count in flags.items() if count > 1], [])

    def test_new_zealand_has_the_squadron_of_1938(self):
        squadron, british = ({s.name.removeprefix(p) for s in all_ships(forces()[tag])}
                             for tag, p in (("NZL", "HMNZS "), ("ENG", "HMS ")))
        self.assertEqual(squadron, {"Leander", "Achilles"})
        self.assertEqual(squadron & british, set())
        self.assertLessEqual({"Dunedin", "Diomede"}, british)

    def test_new_zealand_keeps_the_rest_of_its_old_file(self):
        """set_oob replaces the whole file, so everything but the ships has to be in the new one."""
        def plain(value):
            return tuple((n.key, n.op, plain(n.value)) for n in value) if isinstance(value, list) else value.strip('"')

        def facts(nodes):
            factors = ("start_experience_factor", "start_equipment_factor", "progress")
            leaves = Counter((n.key, float(n.value) if n.key in factors else plain(n.value))
                             for n in walk_nodes(nodes) if not isinstance(n.value, list))
            return Counter(n.key for n in nodes), leaves

        def without_fleet(nodes):
            return [replace(n, value=[c for c in children_of(n) if c.key != "fleet"]) if n.key == "units" else n for n in nodes]

        old, new = without_fleet(oob._nodes("NZL_1933")), without_fleet(parse_text(files()["DHGE_1938_NZL"]))
        self.assertEqual(facts(new), facts(old))

    def test_soviet_ships_in_service(self):
        ships = {s.name: (s.definition, s.equipment) for s in all_ships(forces()["SOV"])}
        self.assertEqual({n for n, (kind, _) in ships.items() if kind == "battleship"},
                         {"Marat", "Oktyabrskaya Revolutsiya", "Parizhskaya Kommuna"})
        self.assertEqual(ships["Oktyabrskaya Revolutsiya"], ships["Marat"])
        baltic = next(t for f in forces()["SOV"].fleets for t in f.task_forces if t.name == "Krasnoznamenny Baltiisky Flot")
        self.assertIn("Oktyabrskaya Revolutsiya", {s.name for s in baltic.ships})
        self.assertNotIn("Gremyashchiy", ships, "in service from August 1939")

    def test_airfields_hold_their_wings(self):
        for tag, power in forces().items():
            self.assertEqual(crowded(power.wings), {}, tag)
            self.assertEqual(len({(s, e) for s, e, _ in power.wings}), len(power.wings), tag)
        self.assertTrue(crowded(((116, "Fighter_equipment_1933", 5000),)))

    def test_a_missing_ship_is_an_error(self):
        fleets = forces()["SIA"].fleets
        for wrong in ({"leave": "HTMS Nobody"}, {"newer": {"HTMS Nobody": "DD_equipment_1933"}}, {"join": {"no force": ()}}):
            with self.assertRaises(ValueError):
                powers.refit(fleets, **wrong)

    def test_the_colony_sails_italian_ships(self):
        text = files()["DHGE_1938_AOI"]
        self.assertIn("owner = ITA", text)
        self.assertNotIn("owner = AOI", text)
        self.assertNotIn('owner = "AOI"', text)


@skip_unless_assets(standalone=True)
class SupplyTests(unittest.TestCase):
    def missing(self, tag, power, known):
        of_archetype, makes, battalions, opens = arsenal()
        out = set()
        for kind in {s.kind for t in power.templates for s in t.regiments + t.support}:
            ready, needs = battalions[kind]
            if not ready and not opens[kind] & known:
                out.add(kind)
            out |= {f"{kind}: {need}" for need in needs if not any(makes[e] & known for e in of_archetype[need])}
        owned = oob._equipment_used(power) if power.equipment_owner is None else {v for u in power.units for v in u.variants}
        return out | {e for e in owned if not makes[e] & known}

    def test_technologies_fill_every_slot(self):
        for tag, power in forces().items():
            self.assertEqual(self.missing(tag, power, all_techs(tag)), set(), tag)
        self.assertTrue(self.missing("AOI", forces()["AOI"], known_techs("AOI")), "the check finds nothing in 1933")

    def test_ships_and_aircraft_of_the_colony_come_from_italy(self):
        _, makes, _, _ = arsenal()
        for equipment in oob._equipment_used(replace(forces()["AOI"], equipment_owner=None)):
            self.assertTrue(makes[equipment] & all_techs("ITA"), equipment)

    def test_technologies_can_be_reached(self):
        for tag in powers.TECHNOLOGIES:
            new, old = powers.technologies(tag), known_techs(tag)
            self.assertEqual(len(new), len(set(new)), tag)
            self.assertFalse(old & set(new), tag)
            known = old | set(new)
            for name in new:
                tech = techs()[name]
                self.assertLess(tech.year, 1939, name)
                self.assertTrue(not tech.before or tech.before & known, f"{tag} {name}: no tech leads to it")
                self.assertLessEqual(tech.needs, known, f"{tag} {name}")
                self.assertFalse(tech.excludes & known, f"{tag} {name}")

    def test_builder_accepts_the_bodies(self):
        for tag, lines in powers.bodies().items():
            self.assertEqual(list(builder.body_problems(world(), tag, "\n".join(lines))), [], tag)

    def test_laws_exist(self):
        ideas = {n.key for p in merged("common/ideas") for b in get_nodes(parse_file(p), "ideas")
                 for c in children_of(b) for n in children_of(c)}
        for laws in powers.LAWS.values():
            self.assertLessEqual(set(laws), ideas)


@skip_unless_assets(standalone=True)
class FactoryTests(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(set(powers.FACTORIES), set(powers.FACTORY_TOTALS))
        for tag, table in powers.FACTORIES.items():
            self.assertEqual(tuple(map(sum, zip(*table.values()))), powers.FACTORY_TOTALS[tag], tag)

    def test_states(self):
        coast = {world().state_of[p] for p, (kind, shore) in world().provinces.items() if kind == "land" and shore and p in world().state_of}
        for tag, table in powers.FACTORIES.items():
            for sid, (civil, military, docks) in table.items():
                with self.subTest(tag, state=sid):
                    self.assertEqual(world().owners[sid], tag)
                    self.assertTrue(not docks or sid in coast)
                    state = world().states[sid]
                    levels = {**state.levels, "industrial_complex": civil, "arms_factory": military, "dockyard": docks}
                    self.assertLessEqual(world().slots_used(sid, levels), world().category_slots[state.category])

    def test_production_fits_the_factories(self):
        for tag, (_, military, docks) in powers.FACTORY_TOTALS.items():
            lines = forces()[tag].lines
            self.assertLessEqual(sum(x.factories for x in lines if x.amount is None), military, tag)
            self.assertLessEqual(sum(x.factories for x in lines if x.amount), docks, tag)
            self.assertTrue(all(0 < x.progress < 1 for x in lines), tag)


if __name__ == "__main__":
    unittest.main()
