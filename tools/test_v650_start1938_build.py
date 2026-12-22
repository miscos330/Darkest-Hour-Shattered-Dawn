"""The 1938 generator: the European map, its limits, refusals, and what it leaves alone in the later starts.

Every build runs against the in-memory overlay; nothing is written.
"""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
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
import start1938_states as data
from bookmark_industry import MARK38_END, MARK38_START, strip_1938_block
from dhge_v630_gencheck import Overlay, capture_writes, compare_with_disk
from pdx_parser import first_scalar, children_of, get_nodes, parse_text

BLOCK_RE = re.compile(re.escape(MARK38_START) + r"(.*?)" + re.escape(MARK38_END), re.S)
LATER_RE = re.compile(r"[ \t]*# \[DHGE_(19(?:46|50))_BOOKMARK_START\].*?# \[DHGE_\1_BOOKMARK_END\]", re.S)
STATE_EFFECTS = {"set_demilitarized_zone", "add_core_of", "add_claim_by", "set_building_level", *data.TRANSFERS.values()}
BASE_ONLY_STATE = 39  # Alto Adige: no start changes it, so it exists only in the base package

# Germany and Poland have 1946 and 1950 blocks, Austria neither; Ireland is a CRLF file.
STUB_BODIES = {
    "GER": "set_stability = 0.5\n1057 = {\n\tset_state_flag = DHGE_s38_test\n}",
    "POL": "set_war_support = 0.55\n",
    "AUS": "set_country_flag = DHGE_s38_test",
    "IRE": "set_country_flag = DHGE_s38_test",
}
STUB_UNITS = {
    "DHGE_1938_POL": 'division_template = {\n\tname = "Dywizja"\n\tregiments = {\n\t\tinfantry = { x = 0 y = 0 }\n\t}\n}\n'
                     'units = {\n\tdivision = {\n\t\tlocation = 13219\n\t\tdivision_template = "Dywizja"\n\t}\n}\n'
                     "air_wings = {\n\t88 = {\n\t}\n}\n",
}


def build38(bodies=STUB_BODIES, units=STUB_UNITS):
    gen38.write_files(gen38.compose(bodies, units))


def without_1938():
    """Overlay in which the files of this start were never generated, whatever the disk holds."""
    overlay = Overlay()
    for folder in (gen38.STATES, gen38.COUNTRIES):
        for path in (gen38.MOD_DIR / folder).glob("*.txt"):
            if MARK38_START.encode() in path.read_bytes():
                text = gen38.read_file(path)
                overlay.put(path, gen38.encode(strip_1938_block(gen38.to_lf(text)), text))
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
        cls.cores, cls.claims = {}, {}
        cls.bunkers = {sid: dict(state.bunkers) for sid, state in cls.states.items()}
        for sid, effects in cls.effects.items():
            cls.cores[sid] = [n.value for n in get_nodes(effects, "add_core_of")]
            cls.claims[sid] = [n.value for n in get_nodes(effects, "add_claim_by")]
            for node in effects:
                if node.key in data.TRANSFERS.values():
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
        last = {max(sid for sid, state in self.states.items() if state.owner == tag): ("GER", tag) for tag in gone}
        self.assertEqual(gone, {"AUS", "SAR"})
        self.assertEqual(self.handovers, last)

    def assertRefused(self, pattern, step, *args):
        overlay = Overlay()
        with self.assertRaisesRegex(gen38.BuildError, pattern):
            run(overlay, lambda: step(*args))
        self.assertEqual(overlay.files, {})

    # --- the map ---

    def test_only_effects_stand_in_the_state_blocks(self):
        self.assertEqual(set(self.effects), {entry["id"] for entry in self.manifest.values()})
        for sid, effects in self.effects.items():
            self.assertTrue(effects, sid)
            self.assertLessEqual({node.key for node in effects}, STATE_EFFECTS, sid)
            zone_at = [i for i, node in enumerate(effects) if node.key == "set_demilitarized_zone"]
            self.assertIn(zone_at, ([], [0]), sid)

    def test_austria_and_the_saar_are_german_and_keep_their_cores(self):
        self.assertEqual({sid for sid, state in self.states.items() if state.owner == "AUS"}, set(data.AUSTRIA))
        self.assertEqual(self.owned("AUS") | self.owned("SAR"), set())
        self.assertEqual(self.owned("GER"), {sid for sid, s in self.states.items() if s.owner in ("GER", "AUS", "SAR")})
        self.assertEqual({sid for sid, cores in self.cores.items() if cores}, set(data.AUSTRIA))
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
                         {69: ["GER"], 74: ["GER"], 1105: ["GER"], 1406: ["GER"], 72: ["POL"]})
        for sid, tags in data.NEW_CLAIMS.items():
            for tag in tags:
                self.assertNotIn(f"add_claim_by = {tag}", self.states[sid].text)

    def test_germany_has_no_demilitarised_zone_left(self):
        zones = {sid for sid in self.owned("GER") if "set_demilitarized_zone = yes" in self.states[sid].text}
        lifted = {sid for sid, effects in self.effects.items() if effects[0].key == "set_demilitarized_zone"}
        self.assertEqual(zones, lifted)
        self.assertEqual(lifted, {42, 51, 806, 807, 808, 809, 961, 1160, 1498})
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
            before = self.before.get(key, path.read_bytes()).decode("utf-8-sig")
            later = LATER_RE.search(text)
            if later:
                self.assertLess(text.index(MARK38_END), later.start(), path.name)
            self.assertEqual("\r\n" in text, "\r\n" in before, path.name)
            self.assertIn(text.count("\r\n"), (0, text.count("\n")), path.name)
            self.assertEqual([m[0] for m in LATER_RE.finditer(text)], [m[0] for m in LATER_RE.finditer(before)], path.name)
            self.assertEqual(squeeze(strip_1938_block(text)), squeeze(strip_1938_block(before)), path.name)
            seen += 1
        self.assertEqual(seen, len(self.manifest) + len(STUB_BODIES))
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
            if path == gen38.RECEIPTS_PATH:  # hashes of whole country files, 1938 block included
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
        lock = json.loads(gen38.ASSETS_LOCK_PATH.read_text(encoding="utf-8"))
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
            run(Overlay(), lambda: with_data("ZONES_LIFTED", (99999,)))
        self.assertRefused("unknown tag QQQ", with_data, "NEW_CLAIMS", {69: ("QQQ",)})
        self.assertRefused("state 1732: PLAIN_HANDOVERS must list", with_data, "PLAIN_HANDOVERS", (806,))
        self.assertRefused("province 1 is not in this state", with_data, "BUNKERS", {69: {1: 1}})
        self.assertRefused("bunker level 5", with_data, "BUNKERS", {69: {11414: 5}})
        for change, message in (((9, 8, 0), "17 buildings in 11 slots"), ((3, 7, 0), r"add up to \(24, 19, 0\)"),
                                ((3, 7, 1), "dockyard without a coast")):
            table = {**data.FACTORIES, "CZE": {**data.FACTORIES["CZE"], 9: change}}
            self.assertRefused(message, with_data, "FACTORIES", table)
        table = {**data.FACTORIES, "CZE": {**data.FACTORIES["CZE"], 10: (0, 0, 0)}}
        self.assertRefused("factories listed for CZE, owner in 1938 is POL", with_data, "FACTORIES", table)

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
        self.assertIn(MARK38_START, text_of(run(Overlay(), lambda: build38({"CZE": weights}, {})),
                                            gen38.MOD_DIR / self.world.country_files["CZE"]))

    def test_bad_unit_files_are_refused(self):
        good = STUB_UNITS["DHGE_1938_POL"]
        sea = next(prov for prov, (kind, _) in self.world.provinces.items() if kind == "sea")
        for text, message in (
            (good.replace("13219", "99999"), "location 99999 is not a land province"),
            (good.replace("13219", str(sea)), f"location {sea} is not a land province"),
            (good.replace("13219", "9567"), "location 9567 belongs to CZE in 1938"),
            (good.replace('division_template = "Dywizja"', 'division_template = "Brygada"'), "unknown template"),
            (good.replace("88 = {", "9 = {"), "air wings in state 9, owner CZE"),
            (good + good, "defined twice"),
        ):
            with self.subTest(message=message):
                self.assertRefused(message, build38, {}, {"DHGE_1938_POL": text})
        self.assertRefused("expected DHGE_1938_<TAG>", build38, {}, {"DHGE_1938_QQQ": good})
        self.assertRefused("expected DHGE_1938_<TAG>", build38, {}, {"POL_1938": good})

    def test_mixed_line_endings_are_refused(self):
        overlay, path = Overlay(), gen38.MOD_DIR / self.states[69].rel
        overlay.put(path, b"state = {\r\n}\n")
        with self.assertRaisesRegex(gen38.BuildError, "mixed line endings"):
            run(overlay, build38)

    # --- the real parts ---

    @unittest.skipUnless(find_spec("start1938_countries") and find_spec("start1938_oob"), "the other 1938 parts are not there yet")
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
