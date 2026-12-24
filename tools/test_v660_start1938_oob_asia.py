"""1938 start: armies, navy, air forces and factories of East Asia (tools/start1938_oob_asia.py)."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import start1938_oob_asia as asia
from _paths import STANDALONE_DIR, skip_unless_assets
from build_1938_bookmark import World
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes
from start1938_states import FACTORY_TYPES, owner_1938

# Owners and Japanese-held provinces of 28 September 1938: scout_china_map.md, sections 1 and 2.
OWNERS = {
    "MAN": "610", "NCG": "608 1559 614 609 597 1034 1446 743", "SCG": "611", "NSG": "825", "MEN": "612 826 827",
    "NRG": "613 868 1620", "PRC": "622 1541", "N4A": "749", "XIJ": "760 829 1759", "QIH": "860",
    "CHI": "833 591 592 593 832 1094 1516 603 748 1031 1626 1627 602 750 744 756 283 828 920 605 753 874 912 1417 863 "
           "861 862 901 902 909 1525",
}
JAPANESE_HELD = {
    598: "12055 7025", 1621: "4001 4091 11928", 1622: "11916 1161 11973 1121",
    606: "7222 12036 10008 10064 4148 1001 7094 10017", 749: "1083 1099 4105 12061 11994 7035", 596: "7191 4042 7120",
    607: "4144 4058 7074 4114 1139 4606 7656 7085 10098 9995 10434", 600: "1628", 620: "7637", 1002: "7071",
    1482: "14792", 615: "4174 12344 12078 4469 10507", 905: "4634 1034 1575",
}
NARROW_JAPANESE, NARROW_CHINESE = (11973, 12061, 7035, 4634), (7571,)
SUBJECTS_AT_PEACE = ("QIH", "NXA", "XIK", "XIJ")
VANISHED = {"NEA", "SHD", "HNN", "GND", "GUZ", "YUL", "TNG", "SCP", "NWB", "GSU"}
JAPANESE_DIVISIONS = {*range(1, 18), *range(19, 24), 26, 27, 101, 106, 108, 109, 110, 114, 116, 998}
MILITARY = 1
CHINESE = re.compile("[一-鿿]")


@lru_cache(maxsize=None)
def world() -> World:
    return World()


@lru_cache(maxsize=None)
def owners() -> dict[int, str]:
    moved = {int(sid): tag for tag, sids in OWNERS.items() for sid in sids.split()}
    return {sid: moved.get(sid, state.owner) for sid, state in world().states.items()}


@lru_cache(maxsize=None)
def controllers() -> dict[int, str]:
    out = {prov: owners()[sid] for sid, state in world().states.items() for prov in state.provinces}
    for sid, provinces in JAPANESE_HELD.items():
        for prov in map(int, provinces.split()):
            if prov not in world().states[sid].provinces:
                raise ValueError(f"province {prov} is not in state {sid}")
            out[prov] = "JAP"
    return out


@lru_cache(maxsize=None)
def neighbours() -> dict[int, set[int]]:
    """Land borders between the provinces of East Asia, read from the province map."""
    rows = [r.split(";") for r in (STANDALONE_DIR / "map/definition.csv").read_text("latin-1").splitlines() if r[:1].isdigit()]
    ident = np.zeros(1 << 24, dtype=np.int32)
    for row in rows:
        ident[int(row[1]) << 16 | int(row[2]) << 8 | int(row[3])] = int(row[0])
    land = {int(row[0]) for row in rows if row[4] == "land"}
    with Image.open(STANDALONE_DIR / "map/provinces.bmp") as image:
        width, height = image.size
        # From Xinjiang to Japan; the rest of the world only costs time.
        area = np.asarray(image.crop((width * 7 // 10, height // 4, width * 9 // 10, height * 3 // 4)).convert("RGB")).astype(np.int64)
    ids = ident[area[..., 0] << 16 | area[..., 1] << 8 | area[..., 2]]
    out: dict[int, set[int]] = {}
    for a, b in ((ids[:, :-1], ids[:, 1:]), (ids[:-1], ids[1:])):
        differ = a != b
        for x, y in np.unique(np.stack([a[differ], b[differ]], 1), axis=0).tolist():
            if x in land and y in land:
                out.setdefault(x, set()).add(y)
                out.setdefault(y, set()).add(x)
    for line in (STANDALONE_DIR / "map/adjacencies.csv").read_text("latin-1").splitlines()[1:]:
        fields = line.split(";")
        if len(fields) > 2 and fields[2] == "impassable":
            x, y = int(fields[0]), int(fields[1])
            out.get(x, set()).discard(y)
            out.get(y, set()).discard(x)
    return out


def front(side: tuple[str, ...], foes: tuple[str, ...]) -> set[int]:
    held = controllers()
    return {p for p, tag in held.items() if tag in side and any(held.get(q) in foes for q in neighbours().get(p, ()))}


@lru_cache(maxsize=None)
def forces():
    return asia.forces()


@lru_cache(maxsize=None)
def definitions(folder: str, outer: str) -> dict[str, list]:
    return {node.key: children_of(node)
            for name in sorted(p.name for p in (STANDALONE_DIR / "common" / folder).glob("*.txt"))
            for block in get_nodes(parse_file(world().content(f"common/{folder}/{name}")), outer)
            for node in children_of(block) if isinstance(node.value, list)}


def units():
    return [(tag, unit) for tag, force in forces().items() for unit in force.units]


def allowed_controllers(tag: str) -> tuple[str, ...]:
    for side in (asia.JAPANESE_SIDE, asia.CHINESE_SIDE):
        if tag in side:
            return side
    return (tag,)


def misplaced(placed) -> list[tuple[str, int]]:
    """Units outside the land their own side holds."""
    provinces, held = world().provinces, controllers()
    return [(tag, u.location) for tag, u in placed
            if provinces[u.location][0] != "land" or held.get(u.location) not in allowed_controllers(tag)]


def empty_posts(posts: set[int], side: tuple[str, ...], placed) -> set[int]:
    return posts - {u.location for tag, u in placed if tag in side}


def needs(force) -> Counter:
    """Equipment by archetype that all divisions of a country want."""
    subunits = definitions("units", "sub_units")
    total: Counter = Counter()
    for unit in force.units:
        template = force.template(unit.template)
        for slot in template.regiments + template.support:
            for block in get_nodes(subunits[slot.kind], "need"):
                for node in children_of(block):
                    total[node.key] += int(node.value)
    return total


def shortfall(force) -> dict[str, float]:
    total: Counter = Counter()
    for unit in force.units:
        for kind, amount in needs(replace(force, units=(unit,))).items():
            total[kind] += amount * (1 - unit.equipment)
    return dict(total)


def archetype(equipment: str) -> str:
    fields = definitions("units/equipment", "equipments")[equipment]
    return first_scalar(fields, "archetype") or equipment


@lru_cache(maxsize=None)
def inherited_stock(tag: str) -> Counter:
    """What the country file puts into the depots at every start. The trucks of Japan are far more than its divisions want;
    they stay, because changing them would change the other starts."""
    stock = Counter()
    for node in parse_file(world().content(world().country_files[tag])):
        if node.key == "add_equipment_to_stockpile":
            kind = first_scalar(children_of(node), "type")
            if not kind.startswith("Motorized"):
                stock[archetype(kind)] += int(first_scalar(children_of(node), "amount"))
    return stock


def overfull_depots(force) -> list[str]:
    lacking, stock = shortfall(force), Counter(inherited_stock(force.tag))
    for equipment, amount in force.stockpile.items():
        stock[archetype(equipment)] += amount
    return [kind for kind, amount in stock.items() if kind in lacking and "armor" not in kind
            and amount >= asia.DEPOT_LIMIT * lacking[kind]]


def factory_problems(table, totals) -> list[str]:
    out = []
    for tag, rows in table.items():
        for sid, levels in rows.items():
            state = world().states[sid]
            if owners()[sid] != tag:
                out.append(f"{sid}: owner {owners()[sid]}")
            used = world().slots_used(sid, dict(zip(FACTORY_TYPES, levels)))
            if used > max(world().category_slots[state.category], world().slots_used(sid, {})):
                out.append(f"{sid}: {used} buildings")
            if levels[2] and not any(world().provinces[p][1] for p in state.provinces):
                out.append(f"{sid}: no coast")
        if tuple(map(sum, zip(*rows.values()))) != totals[tag]:
            out.append(f"{tag}: total")
    return out


def ships():
    return [s for f in asia.japanese_navy().fleets for t in f.task_forces for s in t.ships]


class CompositionTests(unittest.TestCase):
    def test_countries(self):
        self.assertEqual(set(forces()), set("JAP MAN NCG NRG MEN SCG NSG CHI PRC N4A SHX GXC YUN QIH NXA XIK XIJ".split()))
        self.assertFalse(set(forces()) & VANISHED)
        self.assertEqual({t for t in forces()}, set(asia.JAPANESE_SIDE + asia.CHINESE_SIDE + SUBJECTS_AT_PEACE))

    def test_size_of_the_armies(self):
        expected = {"JAP": (86, 668), "CHI": (140, 1199), "MAN": (16, 81), "PRC": (14, 91), "SHX": (11, 67),
                    "GXC": (9, 72), "YUN": (8, 24)}
        for tag, (count, battalions) in expected.items():
            with self.subTest(tag):
                self.assertAlmostEqual(len(forces()[tag].units), count, delta=count * 0.08)
                self.assertAlmostEqual(forces()[tag].battalions, battalions, delta=battalions * 0.08)

    def test_japanese_divisions(self):
        numbers = [u.number for u in forces()["JAP"].units if u.template in (asia.INFANTRY, asia.STANDARD)]
        self.assertEqual(len(numbers), 32)
        self.assertEqual(set(numbers), JAPANESE_DIVISIONS)
        self.assertFalse({18, 104} & set(numbers), "the landing at Canton brings them")

    def test_no_chinese_corps_stands_twice(self):
        # The corps of the warlords that vanish belong to CHI; those of living warlords must not appear there as well.
        found = Counter()
        for tag in (*asia.CHINESE_SIDE, *SUBJECTS_AT_PEACE):
            for unit in forces()[tag].units:
                if unit.number is not None and unit.number < 100:
                    found[unit.number] += 1
                elif match := re.fullmatch(r"(\d+) Juntuán", unit.name or ""):
                    found[int(match[1])] += 1
        self.assertGreater(len(found), 60)
        self.assertEqual([n for n, times in found.items() if times > 1], [])
        # The Guangxi corps stand as divisions, the Yunnan corps as its three divisions.
        self.assertFalse({7, 31, 48, 84, 60} & set(found))

    def test_templates(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                names = [t.name for t in force.templates]
                self.assertEqual(len(names), len(set(names)))
                self.assertEqual(set(names), {u.template for u in force.units})
                for template in force.templates:
                    for slots in (template.regiments, template.support):
                        self.assertEqual(len({(s.x, s.y) for s in slots}), len(slots))
                        self.assertTrue(all(0 <= s.x < 5 and 0 <= s.y < 5 for s in slots))

    def test_names_are_unique(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                groups = {t.name: t.group for t in force.templates}
                numbered = Counter((groups[u.template], u.number) for u in force.units if u.number is not None)
                named = Counter(u.name for u in force.units if u.number is None)
                self.assertEqual([k for c in (numbered, named) for k, n in c.items() if n > 1], [])
                self.assertNotIn(None, named)
                self.assertFalse([k for k in numbered if k[0] is None], "a number needs a name list")
        self.assertEqual([k for k, n in Counter(s.name for s in ships()).items() if n > 1], [])

    def test_factors_are_fractions(self):
        for _, unit in units():
            self.assertTrue(0 <= unit.experience <= 1 and 0 < unit.equipment <= 1, unit)

    def test_landing_template_keeps_its_name(self):
        # DHGE_jap_land.4 creates its divisions from this template.
        self.assertIn("Hohei Shidan", {t.name for t in forces()["JAP"].templates})

    def test_units_behind_the_lines(self):
        events = "".join((STANDALONE_DIR / "events" / n).read_text("utf-8-sig") for n in (
            "DHGE_v480_china_resistance_events.txt", "DHGE_v510_china_resistance_events.txt", "DHGE_v302_n4a_events.txt")
            if (STANDALONE_DIR / "events" / n).exists())
        # The events ask for these templates by name; the divisions in them have names of their own.
        for tag, templates, count in (("PRC", 1, 3), ("CHI", 2, 6), ("N4A", 1, 4)):
            chinese = {t.name for t in forces()[tag].templates if CHINESE.search(t.name)}
            self.assertEqual(len(chinese), templates, tag)
            for name in chinese:
                self.assertIn(f'"{name}"', events)
            self.assertEqual(sum(u.template in chinese for u in forces()[tag].units), count, tag)

    def test_division_names_can_be_read_in_every_language(self):
        """The engine shows the names of a unit file as they are written, in an English game too."""
        self.assertEqual([(tag, u.name) for tag, u in units() if u.name and CHINESE.search(u.name)], [])

    def test_no_division_of_a_later_war_zone(self):
        # Shandong-Jiangsu and Hebei-Chahar were set up in January 1939; no division is named after a war zone at all.
        self.assertEqual([u.name for _, u in units() if u.name and re.search("Zhanqu|战区", u.name)], [])


class ProductionTests(unittest.TestCase):
    def test_lines_use_the_factories(self):
        lines = {tag: sum(line.factories for line in f.lines) for tag, f in forces().items()}
        for tag, totals in asia.FACTORY_TOTALS.items():
            with self.subTest(tag):
                self.assertEqual(lines[tag], totals[MILITARY])
        navy = asia.japanese_navy()
        self.assertEqual(sum(line.factories for line in navy.lines), asia.FACTORY_TOTALS["JAP"][2])
        self.assertTrue(all(0 < line.progress < 1 and line.amount for line in navy.lines))
        self.assertTrue(all(line.amount is None for f in forces().values() for line in f.lines))

    @skip_unless_assets(standalone=True)
    def test_other_countries_use_the_factories_they_have(self):
        held = controllers()
        for tag in set(forces()) - set(asia.FACTORIES):
            free = sum(state.levels.get("arms_factory", 0) for sid, state in world().states.items()
                       if owners()[sid] == tag and not any(held[p] == "JAP" for p in state.provinces))
            with self.subTest(tag):
                self.assertEqual(sum(line.factories for line in forces()[tag].lines), free)

    @skip_unless_assets(standalone=True)
    def test_factories_fit(self):
        self.assertEqual(factory_problems(asia.FACTORIES, asia.FACTORY_TOTALS), [])

    @skip_unless_assets(standalone=True)
    def test_factory_check_finds_errors(self):
        self.assertTrue(factory_problems({"CHI": {620: (20, 0, 0)}}, {"CHI": (20, 0, 0)}))
        self.assertTrue(factory_problems({"CHI": {608: (1, 0, 0)}}, {"CHI": (1, 0, 0)}))
        self.assertTrue(factory_problems({"CHI": {605: (1, 0, 1)}}, {"CHI": (1, 0, 1)}))
        self.assertTrue(factory_problems({"CHI": {620: (1, 0, 0)}}, {"CHI": (2, 0, 0)}))

    @skip_unless_assets(standalone=True)
    def test_depots_stay_below_half_of_the_shortfall(self):
        for tag, force in forces().items():
            with self.subTest(tag):
                self.assertTrue(force.stockpile and all(n > 0 for n in force.stockpile.values()))
                self.assertEqual(overfull_depots(force), [])
                china = replace(force, stockpile={"Small_Arms_equipment_1916": 10**7})
                self.assertEqual(overfull_depots(china), ["infantry_equipment"])


@skip_unless_assets(standalone=True)
class MapTests(unittest.TestCase):
    def test_units_stand_on_land_of_their_own_side(self):
        self.assertEqual(misplaced(units()), [])

    def test_misplaced_units_are_found(self):
        tag, unit = units()[0]
        sea = next(p for p, (kind, _) in world().provinces.items() if kind == "sea")
        self.assertTrue(misplaced([(tag, replace(unit, location=sea))]))
        self.assertTrue(misplaced([(tag, replace(unit, location=4619))]), "a Japanese division in Wuhan")
        self.assertTrue(misplaced([("CHI", replace(unit, location=1034))]), "Japanese-held, owned by SHX")
        self.assertTrue(misplaced([("QIH", replace(unit, location=6999))]), "Qinghai is not at war beside CHI")

    def test_no_front_province_is_empty(self):
        for side, foes, least in ((asia.JAPANESE_SIDE, asia.CHINESE_SIDE, 50), (asia.CHINESE_SIDE, asia.JAPANESE_SIDE, 50)):
            posts = front(side, foes)
            self.assertGreater(len(posts), least)
            self.assertEqual(empty_posts(posts, side, units()), set())

    def test_an_empty_front_province_is_found(self):
        posts = front(asia.JAPANESE_SIDE, asia.CHINESE_SIDE)
        self.assertEqual(empty_posts(posts, asia.JAPANESE_SIDE, [(t, u) for t, u in units() if u.location != 11973]), {11973})

    def test_narrow_points_are_held(self):
        self.assertEqual(empty_posts(set(NARROW_JAPANESE), ("JAP",), units()), set())
        self.assertEqual(empty_posts(set(NARROW_CHINESE), ("CHI",), units()), set())

    def test_lakes_are_empty(self):
        self.assertFalse({u.location for _, u in units()} & {13141, 13171, 13131, 13144, 13142, 13172, 13140})

    def test_airfields(self):
        for tag, force in forces().items():
            self.assertEqual([k for k, n in Counter((s, e) for s, e, _ in force.wings).items() if n > 1], [], tag)
            planes = Counter()
            for sid, _, amount in force.wings:
                planes[sid] += amount
            for sid, amount in planes.items():
                with self.subTest(tag=tag, state=sid):
                    self.assertIn(owners()[sid], allowed_controllers(tag))
                    self.assertLessEqual(amount, 200 * world().states[sid].levels.get("air_base", 0))

    def test_naval_bases(self):
        bases = set()
        for sid, state in world().states.items():
            if owners()[sid] != "JAP":
                continue
            for node in walk_nodes(parse_text(state.text)):
                if node.key and node.key.isdigit() and isinstance(node.value, list) and get_nodes(node.value, "naval_base"):
                    bases.add(int(node.key))
        for fleet in asia.japanese_navy().fleets:
            for place in (fleet.base, *(t.base for t in fleet.task_forces)):
                self.assertIn(place, bases, fleet.name)

    def test_owners_agree_with_the_state_data(self):
        table = {sid: owner_1938(sid, state.owner) for sid, state in world().states.items()}
        if table[749] != "N4A":
            self.skipTest("start1938_states.py does not hold the Chinese states yet")
        self.assertEqual({sid: (table[sid], tag) for sid, tag in owners().items()
                          if tag in forces() and table[sid] != tag}, {})


@skip_unless_assets(standalone=True)
class DefinitionTests(unittest.TestCase):
    def test_equipment_battalions_and_technologies_exist(self):
        equipment, subunits = definitions("units/equipment", "equipments"), definitions("units", "sub_units")
        technologies = definitions("technologies", "technologies")
        for force in (*forces().values(), asia.japanese_navy()):
            with self.subTest(force.tag):
                self.assertEqual(asia.base._equipment_used(force) - set(equipment), set())
                kinds = {s.kind for t in force.templates for s in t.regiments + t.support}
                kinds |= {s.definition for f in force.fleets for t in f.task_forces for s in t.ships}
                self.assertEqual(kinds - set(subunits), set())
        for tag, techs in asia.required_techs().items():
            self.assertEqual(techs - set(technologies), set(), tag)

    def test_required_techs_open_everything_that_is_used(self):
        opened: dict[str, set[str]] = {}
        for tech, fields in definitions("technologies", "technologies").items():
            for key in ("enable_equipments", "enable_subunits"):
                for block in get_nodes(fields, key):
                    for node in children_of(block):
                        opened.setdefault(node.value if node.key is None else node.key, set()).add(tech)
        subunits, needed = definitions("units", "sub_units"), asia.required_techs()
        for force in (*forces().values(), asia.japanese_navy()):
            kinds = {s.kind for t in force.templates for s in t.regiments + t.support
                     if first_scalar(subunits[s.kind], "active") == "no"}
            for item in asia.base._equipment_used(force) | kinds:
                with self.subTest(tag=force.tag, item=item):
                    self.assertTrue(opened[item] & needed[force.tag])
            wanted = needs(force)
            for kind in wanted:
                weapons = {e for e in opened if e in definitions("units/equipment", "equipments") and archetype(e) == kind}
                with self.subTest(tag=force.tag, archetype=kind):
                    self.assertTrue(any(opened[w] & needed[force.tag] for w in weapons), "an empty slot in the divisions")

    def test_a_template_column_holds_one_group(self):
        subunits = definitions("units", "sub_units")
        for tag, force in forces().items():
            for template in force.templates:
                with self.subTest(tag=tag, template=template.name):
                    used = {(s.x, first_scalar(subunits[s.kind], "group")) for s in template.regiments}
                    self.assertEqual(len(used), len({x for x, _ in used}))

    def test_numbers_are_in_the_name_lists(self):
        lists = {}
        for path in (STANDALONE_DIR / "common/units/names_divisions").glob("*.txt"):
            for group in parse_file(world().content(f"common/units/names_divisions/{path.name}")):
                if isinstance(group.value, list):
                    ordered = get_nodes(group.value, "ordered")
                    countries = {n.value if n.key is None else n.key for b in get_nodes(group.value, "for_countries") for n in children_of(b)}
                    lists[group.key] = (countries, {int(n.key) for n in children_of(ordered[0])} if ordered else set(),
                                        first_scalar(group.value, "fallback_name"))
        for tag, force in forces().items():
            for template in force.templates:
                if template.group:
                    self.assertIn(tag, lists[template.group][0])
            for unit in force.units:
                if unit.number is not None:
                    _, numbers, fallback = lists[force.template(unit.template).group]
                    with self.subTest(tag=tag, unit=(unit.template, unit.number)):
                        # A brigade number outside the list gets the same wording from the fallback name.
                        self.assertTrue(unit.number in numbers or (unit.template == asia.BRIGADE and fallback))

    def test_carriers_can_hold_their_aircraft(self):
        by_name = {s.name: s for s in ships()}
        planes = Counter()
        for ship, _, amount in asia.japanese_navy().wings:
            planes[ship.strip('"')] += amount
        for name, amount in planes.items():
            size = first_scalar(definitions("units/equipment", "equipments")[by_name[name].equipment], "carrier_size")
            self.assertLessEqual(amount, 10 * int(size), name)
        carriers = {s.name for s in by_name.values() if s.definition in ("carrier", "escort_carrier")}
        self.assertEqual(set(planes), carriers)


class NavyTests(unittest.TestCase):
    def test_fleet_of_1938(self):
        names = {s.name: s.equipment for s in ships()}
        self.assertEqual(len(names), 228)
        self.assertFalse({"Miyuki", "Isokaze", "Nisshin", "Kashi", "I-21", "Hiryu", "Tone", "Yamato", "Arare", "I-75"} & set(names))
        self.assertLessEqual({"Soryu", "Kumano", "Kinu", "Minegumo", "I-74", "I-121", "Ro-51", "I-51"}, set(names))
        self.assertEqual(names["Kawakaze"], "DD_equipment_1936", "the destroyer of 1937, not the one of 1918")
        izumo = [f.name for f in asia.japanese_navy().fleets for t in f.task_forces for s in t.ships if s.name == "Izumo"]
        self.assertEqual(izumo, ["Dai 3 Kantai"])

    def test_the_land_file_has_no_ships(self):
        self.assertTrue(all(not f.fleets for f in forces().values()))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.files = asia.unit_files()

    def test_names(self):
        self.assertEqual(set(self.files), {f"DHGE_1938_{t}" for t in forces()} | {"DHGE_1938_JAP_navy"})
        self.assertEqual(self.files, asia.unit_files())

    def test_files_say_what_the_data_says(self):
        for tag, force in forces().items():
            nodes = parse_text(self.files[f"DHGE_1938_{tag}"])
            with self.subTest(tag):
                self.assertEqual([first_scalar(children_of(n), "name").strip('"') for n in get_nodes(nodes, "division_template")],
                                 [t.name for t in force.templates])
                written = [children_of(n) for n in get_nodes(children_of(get_nodes(nodes, "units")[0]), "division")]
                self.assertEqual(
                    [(first_scalar(d, "division_template").strip('"'), int(first_scalar(d, "location")),
                      float(first_scalar(d, "start_equipment_factor"))) for d in written],
                    [(u.template, u.location, u.equipment) for u in force.units])
        navy = [n for n in walk_nodes(parse_text(self.files[asia.NAVY_STEM])) if n.key == "ship"]
        self.assertEqual(len(navy), len(ships()))

    def test_no_empty_blocks_and_no_wrong_zero(self):
        for stem, text in self.files.items():
            with self.subTest(stem):
                self.assertNotIn("\u3007", text)
                self.assertFalse(text.startswith("\ufeff"))
                self.assertEqual([n.key for n in walk_nodes(parse_text(text)) if n.value == []], [])
        self.assertNotIn("air_wings", self.files["DHGE_1938_QIH"])


if __name__ == "__main__":
    unittest.main()
