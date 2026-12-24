"""The 1938 generator: the map, its limits, refusals, and what it leaves alone in the later starts.

Every build runs against the in-memory overlay; nothing is written. Apart from test_real_parts_build nothing here needs the
modules that hold the other parts of the start: small stand-ins take their place.
"""
from collections import Counter, defaultdict
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from functools import cache
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as gen38
import build_1946_bookmark as gen46
import build_1950_bookmark as gen50
import start1938_countries as countries
import start1938_states as data
from bookmark_industry import MARK38_END, MARK38_START, strip_1938_block
import dhge_start_gate as gate
from dhge_v630_gencheck import Overlay, capture_writes, compare_with_disk
from pdx_parser import first_scalar, children_of, get_nodes, parse_text

BLOCK_RE = re.compile(re.escape(MARK38_START) + r"(.*?)" + re.escape(MARK38_END), re.S)
LATER_RE = re.compile(r"[ \t]*# \[DHGE_(19(?:46|50))_BOOKMARK_START\].*?# \[DHGE_\1_BOOKMARK_END\]", re.S)
STATE_EFFECTS = {
    "set_demilitarized_zone", "add_core_of", "add_claim_by", "set_building_level", *data.TRANSFERS.values(),
    "remove_core_of", "remove_claim_by", "JAP",  # JAP holds provinces of others
}
BASE_ONLY_STATE = 37  # Sjaelland: no start changes it, so it exists only in the base package

# Germany and Poland have 1946 and 1950 blocks, Austria neither; Ireland is a CRLF file.
STUB_BODIES = {
    "GER": "set_stability = 0.5\n1057 = {\n\tset_state_flag = DHGE_s38_test\n}",
    "POL": "set_war_support = 0.55\n",
    "AUS": "set_country_flag = DHGE_s38_test",
    "IRE": "set_country_flag = DHGE_s38_test",
}
# Countries that lose the capital of 1933. Every build needs them.
CAPITALS = {"CHI": "set_capital = { state = 620 }", "PRC": "set_capital = { state = 622 }", "XIK": "set_capital = { state = 751 }"}
STUB_UNITS = {
    "DHGE_1938_POL": 'division_template = {\n\tname = "Dywizja"\n\tregiments = {\n\t\tinfantry = { x = 0 y = 0 }\n\t}\n}\n'
                     'units = {\n\tdivision = {\n\t\tlocation = 13219\n\t\tdivision_template = "Dywizja"\n\t}\n}\n'
                     "air_wings = {\n\t88 = {\n\t}\n}\n",
}


# Changes hands without an effect: state -> (new owner, owner of 1933).
PLAIN = {
    806: ("GER", "SAR"), 1732: ("GER", "AUS"), 1662: ("AOI", "ETH"), 1759: ("XIJ", "TNG"), 1446: ("NCG", "SHD"),
    1559: ("NCG", "NEA"), 750: ("CHI", "HNN"), 756: ("CHI", "NWB"), 833: ("CHI", "YUL"), 920: ("CHI", "GSU"),
    1417: ("CHI", "SCP"), 1516: ("CHI", "GND"), 1627: ("CHI", "GUZ"),
}
# Owned in 1938 by everybody whose number of states changes, apart from Germany, Ireland and Denmark.
STATES_OWNED = {
    "CHI": 46, "PRC": 2, "N4A": 1, "SHX": 4, "XIK": 3, "QIH": 9, "NXA": 4, "XIJ": 22, "GXC": 3, "YUN": 5, "MAN": 15, "NCG": 8,
    "SCG": 1, "NSG": 1, "MEN": 3, "NRG": 3, "AOI": 23, "BRM": 17, "HAT": 1, "PAR": 3, "BOL": 8, "ITA": 40, "RAJ": 76, "FRA": 134,
}


def build38(bodies=STUB_BODIES, units=STUB_UNITS, factories=None):
    gen38.write_files(gen38.compose({**CAPITALS, **bodies}, units, factories))


@cache
def files_without_1938():
    """Every state and country file that carries this start, with its block taken out."""
    found = []
    for folder in (gen38.STATES, gen38.COUNTRIES):
        for path in (gen38.MOD_DIR / folder).glob("*.txt"):
            if MARK38_START.encode() in path.read_bytes():
                text = gen38.read_file(path)
                found.append((path, gen38.encode(strip_1938_block(gen38.to_lf(text)), text)))
    return tuple(found)


def without_1938():
    """Overlay in which the files of this start were never generated, whatever the disk holds.

    A build with only some of the parts has to begin here. On the real files it would drop hundreds of
    states, and the generator refuses that once a release build has copied the 1938 blocks into the base.
    """
    overlay = Overlay()
    for path, data in files_without_1938():
        overlay.put(path, data)
    for path in (gen38.MOD_DIR / gen38.UNITS).glob("DHGE_1938_*.txt"):
        overlay.delete(path)
    return overlay


def run(overlay, *steps):
    with capture_writes(overlay), redirect_stdout(StringIO()):
        for step in steps:
            step()
    if overlay.refusals:
        raise AssertionError(overlay.refusals)
    return dict(overlay.files)


def key_of(path):
    return os.path.normcase(os.path.abspath(path))


def text_of(files, path):
    return files[key_of(path)].decode("utf-8-sig")


def squeeze(text):
    """Text without blank lines, which the generators may add or drop around their blocks."""
    return [line.rstrip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]


def plain_handover(text):
    """(new owner, owner given back to the later starts) of a state that changes hands without an effect."""
    dated = parse_text(BLOCK_RE.findall(text)[0])
    owners = [first_scalar(children_of(node), "owner") for node in dated]
    return tuple(owners) if any(owners) else None


def guarded_effects(text):
    """Effects of the 1938 block; fails when anything but a plain handover stands outside the start-date guard."""
    blocks = BLOCK_RE.findall(text)
    assert len(blocks) == 1, len(blocks)
    dated = parse_text(blocks[0])
    keys = [(node.key, [n.key for n in children_of(node)]) for node in dated]
    if keys == [("1938.9.28", ["owner"]), ("1939.1.1", ["owner"])]:
        return []
    assert keys in ([("1938.9.28", ["if"])], [("1938.9.28", ["owner", "if"]), ("1939.1.1", ["owner"])]), keys
    inner = children_of(children_of(dated[0])[-1])
    limit = children_of(inner[0])
    assert inner[0].key == "limit" and [(n.key, n.op, n.value) for n in limit] == [("has_start_date", "<", "1939.1.1")]
    return inner[1:]


@unittest.skipUnless((gen38.BASE_DIR / gen38.STATES).is_dir(), "release_standalone is not built")
class Start1938(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = without_1938()
        cls.before = dict(cls.first.files)
        cls.world = gen38.World()
        with capture_writes(cls.first):
            cls.states = cls.world.states
        cls.files = run(cls.first, build38)
        cls.manifest = json.loads(text_of(cls.files, gen38.MANIFEST_PATH))["states"]
        cls.effects = {entry["id"]: guarded_effects(text_of(cls.files, gen38.MOD_DIR / rel)) for rel, entry in cls.manifest.items()}
        cls.owners = {sid: state.owner for sid, state in cls.states.items()}
        cls.handovers = {entry["id"]: found for rel, entry in cls.manifest.items()
                         if (found := plain_handover(text_of(cls.files, gen38.MOD_DIR / rel)))}
        cls.owners |= {sid: new for sid, (new, _) in cls.handovers.items()}
        cls.levels = {sid: Counter(state.levels) for sid, state in cls.states.items()}
        cls.cores, cls.claims, cls.held = {}, {}, {}
        cls.bunkers = {sid: dict(state.bunkers) for sid, state in cls.states.items()}
        for sid, effects in cls.effects.items():
            cls.cores[sid] = [n.value for n in get_nodes(effects, "add_core_of")]
            cls.claims[sid] = [n.value for n in get_nodes(effects, "add_claim_by")]
            for node in effects:
                if node.key == "JAP":
                    held = children_of(node)
                    assert {n.key for n in held} == {"set_province_controller"}, sid
                    cls.held |= {int(n.value): (sid, node.key) for n in held}
                elif node.key in data.TRANSFERS.values():
                    transfer, = children_of(node)
                    assert (transfer.key, transfer.value) == ("transfer_state", "PREV"), sid
                    cls.owners[sid] = node.key
                if node.key == "set_building_level":
                    f = {n.key: n.value for n in children_of(node)}
                    if "province" in f:
                        cls.bunkers[sid][int(f["province"])] = int(f["level"])
                    else:
                        cls.levels[sid][f["type"]] = int(f["level"])

    def owned(self, tag):
        return {sid for sid, owner in self.owners.items() if owner == tag}

    def test_last_state_of_a_country_changes_hands_without_an_effect(self):
        """The game crashes when an effect in the history takes a country's last state (seen live on 2026-12-23)."""
        gone = {state.owner for state in self.states.values()} - set(self.owners.values())
        self.assertEqual(gone, {old for _new, old in PLAIN.values()})
        self.assertEqual(self.handovers, PLAIN)
        left = Counter(state.owner for state in self.states.values())
        for sid in sorted(self.states):
            old, new = self.states[sid].owner, self.owners[sid]
            if old != new:
                self.assertEqual(left[old] == 1, sid in PLAIN, (sid, old))
                left[old] -= 1
                left[new] += 1

    def assertRefused(self, pattern, step, *args):
        overlay = Overlay()
        with self.assertRaisesRegex(gen38.BuildError, pattern):
            run(overlay, lambda: step(*args))
        self.assertEqual(overlay.files, {})

    # --- the map ---

    def test_only_effects_stand_in_the_state_blocks(self):
        self.assertEqual(set(self.effects), {entry["id"] for entry in self.manifest.values()})
        for sid, effects in self.effects.items():
            self.assertTrue(effects or sid in PLAIN, sid)
            self.assertLessEqual({node.key for node in effects}, STATE_EFFECTS, sid)
            zone_at = [i for i, node in enumerate(effects) if node.key == "set_demilitarized_zone"]
            self.assertIn(zone_at, ([], [0]), sid)

    def test_austria_and_the_saar_are_german_and_keep_their_cores(self):
        self.assertEqual({sid for sid, state in self.states.items() if state.owner == "AUS"}, set(data.AUSTRIA))
        self.assertEqual(self.owned("AUS") | self.owned("SAR"), set())
        self.assertEqual(self.owned("GER"), {sid for sid, s in self.states.items() if s.owner in ("GER", "AUS", "SAR")})
        # Nobody else gets a core but Hatay and those who rule occupied or handed-over China.
        self.assertEqual({sid: cores for sid, cores in self.cores.items() if cores and cores != ["GER"]}, {
            803: ["HAT"], 611: ["SCG"], 825: ["NSG"], 749: ["N4A"], **{sid: ["NRG"] for sid in (613, 868, 1620)},
            **{sid: ["NCG"] for sid in (597, 608, 609, 614, 743, 1034, 1446, 1559)}})
        self.assertEqual({sid for sid, cores in self.cores.items() if cores == ["GER"]}, set(data.AUSTRIA))
        for sid in data.AUSTRIA:
            self.assertEqual(self.cores[sid], ["GER"])
            self.assertIn("add_core_of = AUS", self.states[sid].text)
        self.assertIn("add_core_of = GER", self.states[data.SAAR].text)

    def test_spike_island_is_irish_and_east_greenland_danish(self):
        """The 1933 files must still hold what the transfer changes, and leave no foreign core or claim behind."""
        self.assertEqual((self.owners[1282], self.owners[1096], self.owners[1694]), ("IRE", "DEN", "DEN"))
        self.assertEqual({sid for sid, owner in self.owners.items() if owner != self.states[sid].owner}, set(data.TRANSFERS))
        for sid in (data.SPIKE_ISLAND, *data.TREATY_PORTS_LATER):
            self.assertEqual(self.states[sid].owner, "ENG")
            self.assertIn("add_core_of = IRE", self.states[sid].text)
        for sid in data.EAST_GREENLAND:
            self.assertEqual(self.states[sid].owner, "NOR")
            self.assertNotRegex(self.states[sid].text, r"add_(core_of|claim_by) = NOR")

    def test_the_other_borders_stand(self):
        self.assertEqual({self.owners[sid] for sid in data.TREATY_PORTS_LATER}, {"ENG"})
        self.assertEqual(self.owned("CZE"), {9, 69, 70, 71, 72, 73, 74, 75, 664, 1105, 1106, 1107, 1108, 1383, 1406})
        self.assertEqual((self.owners[85], self.owners[188]), ("DNZ", "LIT"))
        self.assertEqual({sid: tags for sid, tags in self.claims.items() if tags},
                         {69: ["GER"], 74: ["GER"], 1105: ["GER"], 1406: ["GER"], 72: ["POL"], **{sid: ["AOI"] for sid in data.ETHIOPIA}})
        for sid, tags in data.NEW_CLAIMS.items():
            for tag in tags:
                self.assertNotIn(f"add_claim_by = {tag}", self.states[sid].text)

    def test_states_of_asia_africa_and_america(self):
        count = Counter(self.owners.values())
        self.assertEqual({tag: count[tag] for tag in STATES_OWNED}, STATES_OWNED)
        before = Counter(state.owner for state in self.states.values())
        changed = {tag for tag in before | count if before[tag] != count[tag]}
        self.assertLessEqual(changed, STATES_OWNED.keys() | {old for _new, old in PLAIN.values()} | {"GER", "IRE", "ENG", "DEN", "NOR"})
        self.assertEqual(self.owners[659], self.states[659].owner, "Aden is handed over by the colonial startup script in every start")
        self.assertEqual((self.owners[688], self.owners[1400]), ("PAR", "PAR"))
        taken = {sid: [(n.key, n.value) for n in effects if n.key.startswith("remove_")] for sid, effects in self.effects.items()}
        self.assertEqual({sid: lost for sid, lost in taken.items() if lost}, {
            688: [("remove_core_of", "BOL")], 1400: [("remove_core_of", "BOL")],
            1430: [("remove_claim_by", "PRU")], 1040: [("remove_claim_by", "PAR")]})

    def test_later_starts_keep_their_owners(self):
        """The gate reads the whole map as the game does: no crash in any start, and 1933, 1946 and 1950 as before."""
        def whole(files):
            generated = {self.first.display[key].relative_to(gen38.MOD_DIR).as_posix(): content for key, content in files.items()
                         if self.first.display[key].is_relative_to(gen38.MOD_DIR) and content is not None}
            return gate.Package({state.rel: self.world.content(state.rel) for state in self.states.values()} | generated)
        old, new = whole(self.before), whole(self.files)
        self.assertEqual(gate.owner_differences(old, new), [])
        self.assertEqual(gate.ownership_problems(new), [])
        played = gate.start_map(new, gate.state_histories(new), gate.START_1938)
        self.assertEqual(played.owners, self.owners)
        self.assertEqual(played.held, self.held)

    def test_occupied_provinces(self):
        self.assertEqual({sid: sorted(p for p, (s, _tag) in self.held.items() if s == sid) for sid, _ in self.held.values()},
                         {sid: sorted(control["JAP"]) for sid, control in data.PROVINCE_CONTROL.items()})
        self.assertEqual({self.owners[sid] for sid, _ in self.held.values()}, {"CHI", "N4A", "SHX"})
        # Wuhan's towns, Changsha, Chongqing and Canton were free, Kaifeng, Xuzhou and Taiyuan were not.
        text = data.startup_control_effect()
        effect, = parse_text(text)
        japan, = children_of(effect)
        self.assertEqual((effect.key, japan.key), (data.CONTROL_EFFECT, "JAP"))
        self.assertEqual(sorted(int(n.value) for n in children_of(japan)), sorted(self.held))

    def test_control_can_move_to_a_startup_effect(self):
        with patch.object(data, "CONTROL_IN_STATE_HISTORY", False):
            files = run(without_1938(), build38)
        for key, content in files.items():
            if content and "states" in self.first.display.get(key, Path()).parts:
                self.assertNotIn(b"set_province_controller", content)
        manifest = json.loads(text_of(files, gen38.MANIFEST_PATH))["states"]
        kept = {entry["id"] for entry in manifest.values()}
        only_control = {sid for sid, effects in self.effects.items() if [n.key for n in effects] == ["JAP"]}
        self.assertEqual(set(self.effects) - kept, only_control)

    @unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "needs numpy and Pillow to read the province map")
    def test_front_in_china(self):
        """Occupied China hangs together, and nobody but three known pockets is cut off behind the Japanese lines."""
        import numpy as np
        from PIL import Image
        ids = np.zeros(1 << 24, np.int32)
        for line in (gen38.BASE_DIR / "map/definition.csv").read_text(encoding="utf-8", errors="replace").splitlines():
            number, red, green, blue, *_rest = line.split(";")
            if number.isdigit():
                ids[int(red) << 16 | int(green) << 8 | int(blue)] = int(number)
        with patch.object(Image, "MAX_IMAGE_PIXELS", None), Image.open(gen38.BASE_DIR / "map/provinces.bmp") as image:
            colours = np.asarray(image.convert("RGB")).astype(np.int32)
        provinces = ids[colours[..., 0] << 16 | colours[..., 1] << 8 | colours[..., 2]]
        china = {"CHI", "PRC", "N4A", "SHX", "GXC", "YUN"}
        japan = {"JAP", "MAN", "MEN", "SCG", "NSG", "NCG", "NRG"}
        side = {prov: "china" if tag in china else "japan" if tag in japan else "" for prov, tag in self.world.control.items()
                if self.world.provinces[prov][0] == "land"}
        neighbours = defaultdict(set)
        for a, b in ((provinces[:, :-1], provinces[:, 1:]), (provinces[:-1], provinces[1:])):
            edge = a != b
            for one, two in np.unique(np.stack([a[edge], b[edge]], 1), axis=0).tolist():
                neighbours[one].add(two)
                neighbours[two].add(one)

        def reach(start):
            found, todo = {start}, [start]
            while todo:
                more = {n for n in neighbours[todo.pop()] if side.get(n) == side[start]} - found
                found |= more
                todo += more
            return found
        capital = max(self.states[620].points.items(), key=lambda item: item[1])[0]
        free = reach(capital)
        cut_off = {prov for prov, who in side.items() if who == "china"} - free
        self.assertEqual({self.world.state_of[prov] for prov in cut_off}, {598, 1621, 1541, 591, 1472, 596})
        self.assertLessEqual({1027, 1203, 1438}, cut_off)  # the Communist base in the Wutai mountains
        self.assertFalse(reach(max(self.states[622].points or {12356: 0})) - free, "Yan'an is cut off")
        occupied = reach(min(prov for prov in self.states[608].provinces if side.get(prov)))
        self.assertLessEqual({prov for prov, (sid, _tag) in self.held.items() if sid not in (1002, 1482, 1621)}, occupied)
        self.assertLessEqual({prov for sid in (613, 611, 610, 612) for prov in self.states[sid].provinces if side.get(prov)}, occupied)

    def test_no_demilitarised_zone_left_where_it_was_void(self):
        zones = {sid for sid in self.owned("GER") if "set_demilitarized_zone = yes" in self.states[sid].text}
        lifted = {sid for sid, effects in self.effects.items() if get_nodes(effects, "set_demilitarized_zone")}
        self.assertLessEqual(zones, lifted)
        self.assertEqual(zones, {42, 51, 806, 807, 808, 809, 961, 1160, 1498})
        self.assertEqual(lifted - zones, {803, 868, 920, 1073, 1074})
        self.assertTrue(all(self.effects[sid][0].value == "no" for sid in lifted))

    def test_factory_totals_and_slots(self):
        for tag, total in {"GER": (100, 90, 15), "CZE": (24, 20, 0), "POL": (26, 16, 2)}.items():
            owned = self.owned(tag)
            self.assertEqual(tuple(sum(self.levels[sid][kind] for sid in owned) for kind in data.FACTORY_TYPES), total, tag)
            for sid in owned:
                state = self.states[sid]
                used = sum(n for kind, n in self.levels[sid].items() if kind in self.world.shared_buildings)
                before = sum(n for kind, n in state.levels.items() if kind in self.world.shared_buildings)
                # The Ruhr starts 1933 one above its slots.
                self.assertLessEqual(used, max(self.world.category_slots[state.category], before), state.rel)
                for kind in data.FACTORY_TYPES:
                    self.assertGreaterEqual(self.levels[sid][kind], state.levels.get(kind, 0), (state.rel, kind))
        self.assertLessEqual({"arms_factory", "industrial_complex", "dockyard", "synthetic_refinery", "fuel_silo"},
                             self.world.shared_buildings)

    def test_china_gets_airfields_and_no_forts(self):
        """The startup effect of the war in China adds the forts of 622 and 749 on top of what the state has."""
        self.assertEqual((self.bunkers[622], self.bunkers[749]), ({}, {}))
        self.assertEqual({sid: self.levels[sid]["air_base"] for sid in (620, 863)}, {620: 2, 863: 2})

    def test_czech_line(self):
        for sid in self.owned("CZE"):
            for prov, level in self.bunkers[sid].items():
                self.assertIn(prov, self.states[sid].provinces)
                self.assertIn(level, range(1, 5))
        north = {prov: level for sid in (9, 69, 74, 75) for prov, level in self.bunkers[sid].items() if level == 4}
        self.assertEqual(set(north), {11414, 16860, 445, 15107, 6562, 6590})
        forts = {sid: levels for sid in self.owned("CZE") if (levels := self.bunkers[sid])}
        self.assertEqual({sid: dict(Counter(levels.values())) for sid, levels in forts.items()}, {
            69: {4: 1, 2: 5, 1: 3},
            9: {4: 1, 1: 1},
            71: {1: 1},
            73: {1: 1},
            74: {4: 3},
            75: {4: 1, 1: 1},
            1105: {2: 1, 1: 1},
            1406: {1: 3},
            70: {1: 1},
            664: {1: 7},
        })

    # --- the files ---

    def test_a_second_run_changes_nothing(self):
        self.assertEqual(run(self.first, build38), self.files)

    def test_blocks_stand_ahead_of_the_later_ones_and_keep_the_rest(self):
        seen = 0
        for key, data38 in self.files.items():
            path = self.first.display[key]
            if path.suffix != ".txt" or path.parent.name == "units" or data38 == self.before.get(key):
                continue
            text = data38.decode("utf-8-sig")
            source = path if path.is_file() else gen38.BASE_DIR / path.relative_to(gen38.MOD_DIR)
            before = (self.before.get(key) or source.read_bytes()).decode("utf-8-sig")
            later = LATER_RE.search(text)
            if later:
                self.assertLess(text.index(MARK38_END), later.start(), path.name)
            self.assertEqual("\r\n" in text, "\r\n" in before, path.name)
            self.assertIn(text.count("\r\n"), (0, text.count("\n")), path.name)
            self.assertEqual([m[0] for m in LATER_RE.finditer(text)], [m[0] for m in LATER_RE.finditer(before)], path.name)
            self.assertEqual(squeeze(strip_1938_block(text)), squeeze(strip_1938_block(before)), path.name)
            seen += 1
        self.assertEqual(seen, len(self.manifest) + len(STUB_BODIES) + len(CAPITALS))
        ireland = text_of(self.files, gen38.MOD_DIR / self.world.country_files["IRE"])
        self.assertIn("\r\n", ireland)

    def test_country_block_gets_the_unit_file(self):
        poland = guarded_effects(text_of(self.files, gen38.MOD_DIR / self.world.country_files["POL"]))
        self.assertEqual([(n.key, n.value) for n in poland], [("set_war_support", "0.55"), ("set_oob", '"DHGE_1938_POL"')])
        self.assertEqual(text_of(self.files, gen38.MOD_DIR / gen38.UNITS / "DHGE_1938_POL.txt"), STUB_UNITS["DHGE_1938_POL"])

    def test_chain_leaves_the_later_starts_byte_identical(self):
        plain = run(without_1938(), gen46.main, gen50.main)
        overlay = without_1938()
        chain = run(overlay, build38, gen46.main, gen50.main)
        with_block = 0
        for key, old in plain.items():
            new, path = chain[key], overlay.display[key]
            if new == old or path.name in {f"{stem}.txt" for stem in STUB_UNITS}:
                continue
            # Hashes of whole country files, 1938 block included, and the list of base files that mod/ leaves alone.
            if path in (gen38.RECEIPTS_PATH, gen38.ASSETS_LOCK_PATH):
                continue
            self.assertIn(path.parent.name, ("states", "countries"), path.name)
            old, new = old.decode("utf-8"), new.decode("utf-8")
            self.assertEqual(len(BLOCK_RE.findall(new)), 1, path.name)
            self.assertEqual([m[0] for m in LATER_RE.finditer(new)], [m[0] for m in LATER_RE.finditer(old)], path.name)
            self.assertEqual(squeeze(strip_1938_block(new)), squeeze(strip_1938_block(old)), path.name)
            with_block += 1
        self.assertGreater(with_block, 60)
        self.assertEqual(run(overlay, build38, gen46.main, gen50.main), chain, "the chain is no fixed point")

    def test_later_starts_ignore_the_order_of_the_generators(self):
        self.assertEqual(
            {k: v for k, v in run(without_1938(), gen46.main, gen50.main, build38).items() if v is not None},
            {k: v for k, v in run(without_1938(), build38, gen46.main, gen50.main).items() if v is not None},
        )

    def test_base_only_state_is_promoted_and_given_back(self):
        state = self.states[BASE_ONLY_STATE]
        own, base = gen38.MOD_DIR / state.rel, gen38.BASE_DIR / state.rel
        self.assertFalse(own.exists())
        # Written only when it changes, and the lock on the disk knows the generated states already.
        lock = json.loads(self.files.get(key_of(gen38.ASSETS_LOCK_PATH)) or gen38.ASSETS_LOCK_PATH.read_bytes())
        overlay = without_1938()
        with patch.object(data, "NEW_CLAIMS", {**data.NEW_CLAIMS, BASE_ONLY_STATE: ("GER",)}):
            files = run(overlay, build38)
        promoted = text_of(files, own)
        self.assertEqual([(n.key, n.value) for n in guarded_effects(promoted)], [("add_claim_by", "GER")])
        self.assertEqual(squeeze(strip_1938_block(promoted)), squeeze(base.read_bytes().decode("utf-8-sig")))
        self.assertIn(state.rel, json.loads(text_of(files, gen38.MANIFEST_PATH))["states"])
        after = json.loads(text_of(files, gen38.ASSETS_LOCK_PATH))
        self.assertEqual(after["count"], lock["count"] - 1)
        self.assertEqual(after["total_bytes"], lock["total_bytes"] - lock["files"][state.rel]["size"])
        self.assertEqual({**after["files"], state.rel: lock["files"][state.rel]}, lock["files"])

        # A folder listing shows the disk, not the overlay, so the promoted file is added to it by hand.
        with patch.object(Path, "glob", autospec=True, side_effect=self.listing(own)):
            files = run(overlay, build38)
        self.assertIsNone(files[key_of(own)])
        self.assertEqual(json.loads(text_of(files, gen38.ASSETS_LOCK_PATH)), lock)

    @staticmethod
    def listing(extra):
        real = Path.glob

        def glob(folder, pattern, **kwargs):
            found = list(real(folder, pattern, **kwargs))
            return iter(found + [extra] if folder == extra.parent and pattern == "*.txt" else found)
        return glob

    def test_leftover_country_block_is_removed(self):
        overlay = without_1938()
        run(overlay, build38)
        files = run(overlay, lambda: build38({}, {}))
        ireland = gen38.MOD_DIR / self.world.country_files["IRE"]
        self.assertEqual(squeeze(text_of(files, ireland)), squeeze(strip_1938_block(ireland.read_bytes().decode("utf-8-sig"))))

    # --- refusals ---

    def test_bad_state_data_is_refused(self):
        def with_data(name, value):
            with patch.object(data, name, value):
                build38()
        with self.assertRaisesRegex(ValueError, "unknown state 99999"):
            run(without_1938(), lambda: with_data("ZONES_LIFTED", (99999,)))
        self.assertRefused("unknown tag QQQ", with_data, "NEW_CLAIMS", {69: ("QQQ",)})
        plain = data.PLAIN_HANDOVERS
        self.assertRefused("state 1732: AUS has no other state left, so PLAIN_HANDOVERS must list it",
                           with_data, "PLAIN_HANDOVERS", tuple(sid for sid in plain if sid != 1732))
        self.assertRefused("state 4: AUS has 12 states left, so PLAIN_HANDOVERS must not list it", with_data, "PLAIN_HANDOVERS", (*plain, 4))
        self.assertRefused("state 9: PLAIN_HANDOVERS must not list it, CZE keeps it", with_data, "PLAIN_HANDOVERS", (*plain, 9))
        self.assertRefused("PLAIN_HANDOVERS names an unknown state", with_data, "PLAIN_HANDOVERS", (*plain, 99999))
        self.assertRefused("province 1 is not in this state", with_data, "BUNKERS", {69: {1: 1}})
        self.assertRefused("bunker level 5", with_data, "BUNKERS", {69: {11414: 5}})
        for change, message in (((9, 8, 0), "17 buildings in 11 slots"), ((3, 7, 0), r"add up to \(24, 19, 0\)"),
                                ((3, 7, 1), "dockyard without a coast")):
            table = {**data.FACTORIES, "CZE": {**data.FACTORIES["CZE"], 9: change}}
            self.assertRefused(message, with_data, "FACTORIES", table)
        table = {**data.FACTORIES, "CZE": {**data.FACTORIES["CZE"], 10: (0, 0, 0)}}
        self.assertRefused("factories listed for CZE, owner in 1938 is POL", with_data, "FACTORIES", table)

    def test_a_country_may_not_run_empty_half_way(self):
        """Hatay is given state 803 and could own more later: what counts is what it has when its turn comes."""
        small, = (sid for sid, state in self.states.items() if state.owner == "DNZ")
        later = next(sid for sid, owner in sorted(self.owners.items()) if sid > small and owner == "ENG")
        transfers = {**data.TRANSFERS, small: "GER", later: "DNZ"}
        with patch.object(data, "TRANSFERS", transfers):
            self.assertRefused(f"state {small}: DNZ has no other state left", build38)

    def test_cores_claims_zones_and_modifiers_must_fit_the_map(self):
        for name, value, message in (
            ("LOST_CORES", {69: ("BOL",)}, "state 69: BOL has no core to lose"),
            ("LOST_CLAIMS", {69: ("BOL",)}, "state 69: BOL has no claim to lose"),
            ("NEW_CORES", {**data.NEW_CORES, data.SAAR: ("GER",)}, "state 806: GER has this core already"),
            ("ZONES_LIFTED", (*data.ZONES_LIFTED, 69), "state 69: no demilitarised zone to lift"),
            ("STATE_MODIFIERS", {69: ("DHGE_s38_no_such_modifier",)}, "unknown dynamic modifier DHGE_s38_no_such_modifier"),
            ("AIR_BASES", {64: 0}, "state 64: the air base shrinks"),
        ):
            with self.subTest(name), patch.object(data, name, value):
                self.assertRefused(message, build38)
        modifier = min(self.world.dynamic_modifiers)
        with patch.object(data, "STATE_MODIFIERS", {69: (modifier,)}):
            text = text_of(run(without_1938(), build38), gen38.MOD_DIR / self.states[69].rel)
        self.assertEqual([[(n.key, n.value) for n in children_of(node)] for node in get_nodes(guarded_effects(text), "add_dynamic_modifier")],
                         [[("modifier", modifier)]])

    def test_bad_control_is_refused(self):
        lake = next(p for p, (kind, _) in self.world.provinces.items() if kind == "lake" and p in self.world.state_of)
        sid = self.world.state_of[lake]
        enemy = "JAP" if self.owners[sid] != "JAP" else "CHI"
        for control, message in (
            ({sid: {enemy: (lake,)}}, f"state {sid}: controlled province {lake} is a lake, not land"),
            ({620: {"JAP": (7637, 7637)}}, "control of province 7637 is given twice"),
            ({620: {"JAP": (7637,), "MAN": (7637,)}}, "control of province 7637 is given twice"),
            ({620: {"JAP": (7071,)}}, "controlled province 7071 is not in this state"),
            ({620: {"CHI": (7637,)}}, "CHI owns the state"),
            ({620: {"ETH": (7637,)}}, "control for ETH, which has no state in 1938"),
            ({99999: {"JAP": (7637,)}}, "PROVINCE_CONTROL names unknown state 99999|1938 data names unknown state 99999"),
        ):
            with self.subTest(message), patch.object(data, "PROVINCE_CONTROL", control):
                with self.assertRaisesRegex(ValueError, message):
                    run(without_1938(), build38)

    def test_factory_tables_of_other_parts(self):
        def tables(tag, change=None):
            """What the country has in 1933 on its states of 1938, so that only the change is wrong."""
            table = {sid: tuple(self.states[sid].levels.get(kind, 0) for kind in data.FACTORY_TYPES)
                     for sid, owner in self.owners.items() if owner == tag}
            return {**data.FACTORIES, tag: {sid: row for sid, row in {**table, **(change or {})}.items() if row and any(row)}}
        hungary = tables("HUN")
        total = tuple(map(sum, zip(*hungary["HUN"].values())))
        with patch.object(data, "FACTORY_TOTALS", {**data.FACTORY_TOTALS, "HUN": total}):
            run(without_1938(), lambda: build38(STUB_BODIES, STUB_UNITS, hungary))
            rich = max(hungary["HUN"], key=lambda sid: sum(hungary["HUN"][sid]))
            self.assertRefused(f"state {rich}: HUN would lose .* of 1933", build38, {}, {}, tables("HUN", {rich: None}))
            self.assertRefused("buildings in", build38, {}, {}, tables("HUN", {rich: (90, 0, 0)}))
        given_up = {**hungary, "HUN": {**hungary["HUN"], rich: (0, 0, 0)}}
        rest = tuple(map(sum, zip(*given_up["HUN"].values())))
        with patch.object(data, "FACTORY_TOTALS", {**data.FACTORY_TOTALS, "HUN": rest}):
            text = text_of(run(without_1938(), lambda: build38({}, {}, given_up)), gen38.MOD_DIR / self.states[rich].rel)
        self.assertIn("level = 0", BLOCK_RE.findall(text)[0])
        self.assertRefused("LUX: no target in FACTORY_TOTALS", build38, {}, {}, tables("LUX"))

    def test_bad_country_bodies_are_refused(self):
        for body, message in (
            ('set_oob = "X"', "set_oob is written by the builder"),
            ("if = {\n\tset_oob = X\n}", "set_oob is written by the builder"),
            ("capital = 9", "'capital' does not belong"),
            ("1938.9.28 = { set_stability = 0.5 }", "does not belong"),
            ("\tset_stability = 0.5", "not indented from zero"),
            ("if = {", "Unclosed|brace|unclosed"),
            ("99999 = { set_state_flag = x }", "unknown state 99999"),
            ("add_state_claim = 99999", "unknown state 99999"),
            ("QQQ = { set_country_flag = x }", "unknown tag QQQ"),
            ("9 = { set_building_level = { type = bunker level = 1 province = 99999 } }", "unknown province 99999"),
            ("", "empty"),
        ):
            with self.subTest(body=body):
                self.assertRefused(message, build38, {"CZE": body}, {})
        self.assertRefused("unknown tag QQQ", build38, {"QQQ": "set_stability = 0.5"}, {})
        weights = "random_list = {\n\t99999 = { set_country_flag = DHGE_s38_test }\n}"
        self.assertIn(MARK38_START, text_of(run(without_1938(), lambda: build38({"CZE": weights}, {})),
                                            gen38.MOD_DIR / self.world.country_files["CZE"]))

    def test_bad_unit_files_are_refused(self):
        good = STUB_UNITS["DHGE_1938_POL"]
        sea = next(prov for prov, (kind, _) in self.world.provinces.items() if kind == "sea")
        for text, message in (
            (good.replace("13219", "99999"), "location 99999 is not a land province"),
            (good.replace("13219", str(sea)), f"location {sea} is not a land province"),
            (good.replace("13219", "9567"), "location 9567 is held by CZE in 1938"),
            (good.replace('division_template = "Dywizja"', 'division_template = "Brygada"'), "unknown template"),
            (good.replace("88 = {", "9 = {"), "air wings in state 9, held by CZE"),
            (good + good, "defined twice"),
        ):
            with self.subTest(message=message):
                self.assertRefused(message, build38, {}, {"DHGE_1938_POL": text})
        self.assertRefused("expected DHGE_1938_<TAG>", build38, {}, {"DHGE_1938_QQQ": good})
        self.assertRefused("expected DHGE_1938_<TAG>", build38, {}, {"POL_1938": good})

    def test_units_stand_where_their_side_holds_the_ground(self):
        def units(tag, prov):
            army = STUB_UNITS["DHGE_1938_POL"].replace("13219", str(prov)).replace("88 = {\n\t}", "")
            return {f"DHGE_1938_{tag}": army, **({"DHGE_1938_JAP_navy": "units = {\n}\n"} if tag == "JAP" else {})}
        def prov_of(sid):
            return next(p for p in self.states[sid].provinces if self.world.provinces[p][0] == "land" and self.world.control[p] == self.owners[sid])
        kaifeng = data.PROVINCE_CONTROL[607]["JAP"][0]
        war = "\n".join(["set_autonomy = { target = NCG autonomous_state = AUTONOMY_PUPPET }", "declare_war_on = { target = CHI type = x }",
                         "NCG = { add_to_war = { targeted_alliance = JAP enemy = CHI } }", "SHX = { add_to_war = { targeted_alliance = CHI enemy = JAP } }"])
        for tag, prov, bodies, wanted in (
            ("JAP", kaifeng, {}, None),  # occupied, though the state is Chinese
            ("CHI", kaifeng, {"JAP": war}, f"location {kaifeng} is held by JAP"),
            ("JAP", prov_of(608), {}, f"location {prov_of(608)} is held by NCG"),
            ("JAP", prov_of(608), {"JAP": war}, None),
            ("NCG", kaifeng, {"JAP": war}, None),
            ("CHI", prov_of(621), {}, f"location {prov_of(621)} is held by SHX"),
            ("CHI", prov_of(621), {"JAP": war}, None),  # on the same side of a war of this run
        ):
            with self.subTest(tag=tag, prov=prov, war=bool(bodies)):
                bodies = {**bodies, **({"CHI": CAPITALS["CHI"]})}
                if wanted:
                    self.assertRefused(wanted, build38, bodies, units(tag, prov))
                else:
                    run(without_1938(), lambda: build38(bodies, units(tag, prov)))

    def test_ships_need_a_naval_base(self):
        port, state = next((p, s) for s in self.states.values() if s.owner == "POL" for p in s.naval_bases)
        dry = next(p for p in state.provinces if p not in state.naval_bases and self.world.provinces[p][0] == "land")
        text = STUB_UNITS["DHGE_1938_POL"].replace("units = {", "units = {\n\tfleet = {\n\t\tname = x\n\t\tnaval_base = %d\n\t}")
        run(without_1938(), lambda: build38({}, {"DHGE_1938_POL": text % port}))
        self.assertRefused(f"province {dry} has no naval base", build38, {}, {"DHGE_1938_POL": text % dry})

    def test_unit_files_with_other_names_are_loaded_by_a_script(self):
        good = STUB_UNITS["DHGE_1938_POL"]
        east = good[good.index("units = {"):]  # uses the templates of the main file
        both = {"DHGE_1938_POL": good, "DHGE_1938_POL_east": east}
        self.assertRefused("DHGE_1938_POL_east: nothing loads it", build38, {}, both)
        files = run(without_1938(), lambda: build38({"POL": 'load_oob = "DHGE_1938_POL_east"'}, both))
        poland = guarded_effects(text_of(files, gen38.MOD_DIR / self.world.country_files["POL"]))
        self.assertEqual([(n.key, n.value) for n in poland], [("load_oob", '"DHGE_1938_POL_east"'), ("set_oob", '"DHGE_1938_POL"')])
        # KMT is another name of China: it has no history file that could take a set_oob.
        self.assertRefused("DHGE_1938_KMT: nothing loads it", build38, {}, {"DHGE_1938_KMT": good})

    def test_a_fleet_of_1933_is_replaced(self):
        army = STUB_UNITS["DHGE_1938_POL"].replace("13219", str(data.PROVINCE_CONTROL[607]["JAP"][0])).replace("88 = {\n\t}", "")
        self.assertRefused("JAP: its history loads the fleet .?JAP_1933_navy.* only a DHGE_1938_JAP_navy replaces", build38, {}, {"DHGE_1938_JAP": army})
        files = run(without_1938(), lambda: build38({}, {"DHGE_1938_JAP": army, "DHGE_1938_JAP_navy": "units = {\n}\n"}))
        japan = guarded_effects(text_of(files, gen38.MOD_DIR / self.world.country_files["JAP"]))
        self.assertEqual([(n.key, n.value) for n in japan], [("set_oob", '"DHGE_1938_JAP"'), ("set_naval_oob", '"DHGE_1938_JAP_navy"')])
        self.assertRefused("set_naval_oob is written by the builder", build38, {"JAP": 'set_naval_oob = "x"'}, {})

    def test_the_division_of_spain_is_read_from_its_effect(self):
        effects = {node.key: node.value for node in gate.parse("""
            start = { create_dynamic_country = { original_tag = SPA set_cosmetic_tag = SPN transfer_state = 166 }
                      166 = { transfer_state_to = SPN } every_state = { limit = { OR = { state = 169 state = 170 } } transfer_state_to = SPN }
                      deeper = yes }
            deeper = { SPA = { set_province_controller = 3810 transfer_state = 176 } deeper = yes }""")}
        self.assertEqual(list(gen38.handed_over(effects, "start")),
                         [(166, None, "SPN"), (166, None, "SPN"), (169, None, "SPN"), (170, None, "SPN"), (None, 3810, "SPA"), (176, None, "SPA")])

    def test_wars_and_subjects_need_living_countries(self):
        for body, message in (
            ("declare_war_on = { target = ETH type = x }", "JAP: declare_war_on needs ETH, which has no state"),
            ("set_autonomy = { target = NEA autonomous_state = AUTONOMY_PUPPET }", "JAP: set_autonomy needs NEA"),
            ("add_to_faction = SHD", "JAP: add_to_faction needs SHD"),
        ):
            self.assertRefused(message, build38, {"JAP": body}, {})

    def test_a_lost_capital_is_refused(self):
        for tag in CAPITALS:
            self.assertRefused(f"{tag}: its capital \\d+ belongs to", build38, {tag: "set_stability = 0.5"}, {})
        self.assertRefused("POL: its capital 9 belongs to CZE", build38, {"POL": "set_capital = { state = 9 }"}, {})

    # --- the parts of the other modules ---

    def test_a_missing_part_is_named(self):
        with self.assertRaisesRegex(countries.PartError, r"tools/start1938_nowhere\.py is missing"):
            countries.load_part("start1938_nowhere")
        with patch.object(countries, "NEW_PARTS", ("start1938_nowhere",)):
            self.assertRefused(r"tools/start1938_nowhere\.py is missing", gen38.main)
        with patch.object(gen38, "UNIT_PARTS", ("start1938_nowhere",)), self.assertRaises(countries.PartError):
            gen38.unit_parts()

    def test_parts_are_joined_behind_the_old_lines(self):
        joined = countries.country_bodies({"a": {"JAP": ["set_country_flag = x"]}, "b": {"XIK": ["set_stability = 0.5"]}})
        alone = countries.country_bodies({})
        self.assertEqual(joined, {**alone, "JAP": alone["JAP"] + "set_country_flag = x\n", "XIK": "set_stability = 0.5\n"})

    def test_two_parts_may_not_settle_the_same(self):
        for first, second, message in (
            ("set_stability = 0.5", "set_stability = 0.6", "both write set_stability"),
            ("set_autonomy = { target = MAN autonomous_state = X }", "set_autonomy = { target = MAN autonomous_state = Y }", "set_autonomy MAN"),
            ("set_autonomy = { target = MAN autonomous_state = X }", "set_autonomy = { target = MEN autonomous_state = X }", None),
            ("add_ideas = { a b }", "add_ideas = b", "add_ideas b"),
            ("add_ideas = { a b }", "remove_ideas = b", None),
            ("promote_character = { character = a }", "create_country_leader = { name = b }", "both write the leader"),
            ("set_party_name = { ideology = democratic name = a }", "set_party_name = { ideology = fascist name = a }", None),
            ("set_country_flag = a", "set_country_flag = a", "set_country_flag a"),
        ):
            with self.subTest(first=first, second=second):
                parts = [("one", {"JAP": [first]}), ("two", {"JAP": [second]})]
                if message is None:
                    self.assertEqual(countries.merged(parts), {"JAP": [first, second]})
                else:
                    with self.assertRaisesRegex(countries.PartError, f"JAP: .*{message}"):
                        countries.merged(parts)
        with self.assertRaisesRegex(countries.PartError, "not a list of strings"):
            countries.merged([("one", {"JAP": "set_stability = 0.5"})])

    def test_vanished_warlords_are_no_subjects(self):
        gone = {"NEA", "SHD", "HNN", "GND", "GUZ", "YUL", "TNG", "SCP"}
        subjects = {first_scalar(children_of(node), "target")
                    for node in get_nodes(parse_text(countries.country_bodies({})["CHI"]), "set_autonomy")}
        self.assertEqual(subjects & gone, set())
        self.assertLessEqual({"SHX", "XIK", "QIH", "NXA", "GXC", "YUN"}, subjects)

    def test_mixed_line_endings_are_refused(self):
        overlay, path = Overlay(), gen38.MOD_DIR / self.states[69].rel
        overlay.put(path, b"state = {\r\n}\n")
        with self.assertRaisesRegex(gen38.BuildError, "mixed line endings"):
            run(overlay, build38)

    # --- the real parts ---

    @unittest.skipUnless(all(find_spec(name) for name in (*countries.NEW_PARTS, *gen38.UNIT_PARTS)), "the other 1938 parts are not there yet")
    def test_real_parts_build(self):
        overlay = without_1938()
        files = run(overlay, gen38.main)
        for key, content in files.items():
            if overlay.display[key].parent.name == "countries":
                guarded_effects(content.decode("utf-8-sig"))
        self.assertEqual(run(overlay, gen38.main), files)

    @unittest.skipUnless(gen38.MANIFEST_PATH.is_file(), "the 1938 files are not generated yet")
    def test_disk_matches_the_generator(self):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = gen38._cli(["--check"])
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())


if __name__ == "__main__":
    unittest.main()
