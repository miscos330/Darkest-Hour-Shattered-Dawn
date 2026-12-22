"""The 1946 and 1950 bookmark generators must neither read, move nor delete 1938.9.28 blocks.

Everything runs against an in-memory overlay seeded with synthetic 1938 blocks; nothing is written.
"""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1946_bookmark as gen46
import build_1950_bookmark as gen50
from bookmark_industry import MARK38_END, MARK38_START, place_dated_block, strip_1938_block
from dhge_v630_gencheck import Overlay, capture_writes

MOD = gen46.MOD_DIR
MARKS = (
    (gen46.C1933_MARK_START, gen46.C1933_MARK_END),
    (MARK38_START, MARK38_END),
    (gen46.STATE_MARK_START, gen46.STATE_MARK_END),
    (gen50.MARK50_START, gen50.MARK50_END),
)
UNLISTED_SAMPLE = 5


def read(path):
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def key_of(path):
    """Key the overlay files a path under."""
    return os.path.normcase(os.path.abspath(path))


def put(overlay, path, text):
    overlay.put(path, text.encode("utf-8"))


def insert_block(text, block, is_state):
    """Put a 1938 block ahead of the 1946 and 1950 blocks, or where a first build would put it."""
    later = re.search(r"^[ \t]*# \[DHGE_19(?:46|50)_BOOKMARK_START\]", text, re.M)
    if later:
        at = later.start()
    elif is_state:
        close = gen46.find_history_close_index(text)
        at = text.rfind("\n", 0, close) + 1
    else:
        at = len(text)
    return text[:at] + block + text[at:]


def state_block(text):
    """Worst case: 1938 adds every core that 1946 adds, moves the state, and names another owner's tag."""
    cores = sorted(set(re.findall(r"add_core_of = ([A-Z0-9]{3})", text)) | {"SOV", "POL", "GER"})
    lines = [MARK38_START, "1938.9.28 = {", "\tif = {", "\t\tlimit = { has_start_date < 1939.1.1 }"]
    lines += ["\t\tGER = { transfer_state = PREV }"] + [f"\t\tadd_core_of = {c}" for c in cores]
    lines += ["\t\tset_building_level = { type = infrastructure level = 4 instant_build = yes }", "\t}", "}", MARK38_END]
    return "".join(f"\t\t{line}\n" for line in lines) + "\n"


COUNTRY_BLOCK = f"""{MARK38_START}
1938.9.28 = {{
	if = {{
		limit = {{ has_start_date < 1939.1.1 }}
		set_technology = {{ Skilled_Workforce = 1 Small_Arms_1935 = 1 }}
		add_ideas = test_idea
	}}
}}
{MARK38_END}

"""


def run(overlay, *steps):
    with capture_writes(overlay), redirect_stdout(StringIO()):
        for step in steps:
            step()
    if overlay.refusals:
        raise AssertionError(overlay.refusals)
    return dict(overlay.files)


def build46():
    _, provinces = gen46.build_state_overrides()
    gen46.update_country_histories()
    gen46.generate_1946_oobs(provinces)


def build50():
    provinces = gen50.build_state_overrides()
    gen50.update_country_histories()
    gen50.generate_1950_oobs(provinces)


class BlockPlacement(unittest.TestCase):
    A, Z = gen46.STATE_MARK_START, gen46.STATE_MARK_END
    LATER = gen50.MARK50_START

    def place(self, text, block):
        return place_dated_block(text, block, self.A, self.Z, self.LATER)

    def test_place_dated_block(self):
        new, old = f"{self.A}\nnew\n{self.Z}", f"{self.A}\nold\n{self.Z}"
        self.assertIsNone(self.place("base\n", new))
        self.assertEqual(self.place(f"base\n\n{self.LATER}\n", new), f"base\n\n{new}\n\n{self.LATER}\n")
        # In place, so the spacing around the block never grows.
        self.assertEqual(self.place(f"base\n\n\n{old}\n{self.LATER}\n", new), f"base\n\n\n{new}\n{self.LATER}\n")
        # Older runs appended 1946 after 1950.
        self.assertEqual(self.place(f"base\n\n{self.LATER}\nx\n\n{old}\n", new), f"base\n\n{new}\n\n{self.LATER}\nx\n")

    def test_marked_blocks_in_the_mod_are_paired_and_in_date_order(self):
        for sub in ("countries", "states"):
            for path in (MOD / "history" / sub).glob("*.txt"):
                text = read(path)
                spans = []
                for start, end in MARKS:
                    # 1933 guards may be several; the dated blocks are one each.
                    self.assertEqual(text.count(start), text.count(end), path.name)
                    if start == gen46.C1933_MARK_START:
                        continue
                    self.assertLessEqual(text.count(start), 1, (path.name, start))
                    if start in text:
                        spans.append((text.index(start), text.index(end)))
                flat = [i for span in spans for i in span]
                self.assertEqual(flat, sorted(flat), path.name)


@unittest.skipUnless(gen46.BASE_STATES_DIR.is_dir(), "release_standalone is not built")
class GeneratorsIgnore1938(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads(gen50.MANIFEST_1950_PATH.read_text(encoding="utf-8"))["states"]
        cls.listed = {Path(rel).name for rel in manifest}
        cls.in_1946 = {Path(rel).name for rel in json.loads(gen46.MANIFEST_PATH.read_text(encoding="utf-8"))["states"]}
        cls.unlisted = sorted(p.name for p in gen46.BASE_STATES_DIR.glob("*.txt") if p.name not in cls.listed)[:UNLISTED_SAMPLE]
        cls.countries = sorted(p.name for p in gen46.MOD_COUNTRIES_DIR.glob("*.txt") if "_BOOKMARK_START]" in read(p))

    def seed(self, with_1938, fresh):
        """Overlay holding the dated history files, optionally without 1946/1950 blocks and with 1938 ones."""
        overlay, blocks = Overlay(), {}
        paths = [(gen46.MOD_STATES_DIR / n, True) for n in sorted(self.listed) + self.unlisted]
        paths += [(gen46.MOD_COUNTRIES_DIR / n, False) for n in self.countries]
        for path, is_state in paths:
            text = read(path if path.is_file() else gen46.BASE_STATES_DIR / path.name)
            block = state_block(text) if is_state else COUNTRY_BLOCK
            if fresh:
                text = gen46.strip_marker_block(text, gen46.STATE_MARK_START, gen46.STATE_MARK_END)
                text = gen46.strip_marker_block(text, gen50.MARK50_START, gen50.MARK50_END).rstrip() + "\n"
            if with_1938 and MARK38_START not in text:
                text = insert_block(text, block, is_state)
                blocks[path] = block
            put(overlay, path, text)
        return overlay, blocks

    def assert_ordered(self, files, blocks, at_least):
        checked = 0
        for path in blocks:
            text = files[key_of(path)].decode("utf-8")
            found = [text.index(start) for start, _ in MARKS[1:] if start in text]
            self.assertEqual(found, sorted(found), path.name)
            checked += len(found) > 1
        self.assertGreaterEqual(checked, at_least)

    def check_against_plain_run(self, fresh):
        plain_overlay, _ = self.seed(False, fresh)
        plain46 = run(plain_overlay, build46)
        plain = run(plain_overlay, build50)
        overlay, blocks = self.seed(True, fresh)
        after46 = run(overlay, build46)
        self.assert_ordered(after46, blocks, len(self.in_1946))
        after = run(overlay, build50)
        self.assert_ordered(after, blocks, len(self.listed))

        self.assertEqual(plain.keys(), after.keys())
        receipts = key_of(gen50.OVERRIDE_RECEIPTS_PATH)
        by_key = {key_of(p): b for p, b in blocks.items()}
        for before_files, files in ((plain46, after46), (plain, after)):
            for key, raw in before_files.items():
                got = files[key]
                block = by_key.get(key)
                if block:
                    self.assertEqual(got.count(block.encode()), 1, key)
                    got = got.replace(block.encode(), b"")
                    # Where the block was the last thing in a file, only the blank line around it may differ.
                    if fresh:
                        got, raw = (re.sub(rb"\n(?:[ \t]*\n)+", b"\n", x) for x in (got, raw))
                if key == receipts:
                    got, raw = (self.without_current_hashes(x) for x in (got, raw))
                self.assertEqual(got, raw, key)

        # A second run of the whole chain, and of 1946 alone, changes nothing.
        for step in (build46, build50):
            again = run(overlay, step)
            self.assertEqual([k for k in again.keys() | after.keys() if again.get(k) != after.get(k)], [])

    @staticmethod
    def without_current_hashes(raw):
        """current_sha256/current_size_bytes describe the whole country file, 1938 block included."""
        data = json.loads(raw)
        for row in data["overrides"].values():
            row.pop("current_sha256", None)
            row.pop("current_size_bytes", None)
        return data

    def test_1938_blocks_survive_a_rerun_on_the_current_files(self):
        self.check_against_plain_run(fresh=False)

    def test_1938_blocks_survive_a_first_build(self):
        self.check_against_plain_run(fresh=True)

    def test_state_files_on_disk_are_a_fixed_point(self):
        # 1946 alone must not push its block behind the 1950 one.
        for step in (build46, build50):
            files = run(Overlay(), step)
            for path in gen46.MOD_STATES_DIR.glob("*.txt"):
                raw = files.get(key_of(path))
                if raw is not None:
                    self.assertEqual(raw, path.read_bytes().replace(b"\r\n", b"\n"), path.name)

    def test_cleanup_keeps_states_that_1938_uses(self):
        marker, listed, dropped = self.unlisted[:3]
        for gen, manifest_path, build, start, end in (
            (gen46, gen46.MANIFEST_PATH, build46, gen46.STATE_MARK_START, gen46.STATE_MARK_END),
            (gen50, gen50.MANIFEST_1950_PATH, build50, gen50.MARK50_START, gen50.MARK50_END),
        ):
            overlay = Overlay()
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for name in (marker, listed, dropped):
                manifest["states"][f"history/states/{name}"] = {}
                text = read(gen.BASE_STATES_DIR / name)
                if name == marker:
                    text = insert_block(text, state_block(text), True)
                stale = f"\t\t{start}\n\t\t1946.1.1 = {{ owner = SOV }}\n\t\t{end}\n"
                close = text.rfind("\n", 0, gen.find_history_close_index(text)) + 1
                put(overlay, gen.MOD_STATES_DIR / name, text[:close] + stale + text[close:])
            put(overlay, manifest_path, json.dumps(manifest))
            put(overlay, gen.MANIFEST_1938_PATH, json.dumps({"states": {f"history/states/{listed}": {}}}))
            files = run(overlay, build)
            for name in (marker, listed):
                raw = files[key_of(gen.MOD_STATES_DIR / name)]
                self.assertIsNotNone(raw, (gen.__name__, name))
                self.assertNotIn(start.encode(), raw)
                self.assertEqual(MARK38_START.encode() in raw, name == marker)
            self.assertIsNone(files[key_of(gen.MOD_STATES_DIR / dropped)], gen.__name__)

    def test_1946_refuses_to_drop_lines_that_only_the_disk_has(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "TUR - Turkey.txt"
            path.write_text("1946.1.1 = {\n\t# by hand\n\tset_oob = \"HAND\"\n}\n", encoding="utf-8")
            overlay = Overlay()
            put(overlay, path, "1946.1.1 = {\n}\n")
            self.assertEqual(gen46.lines_lost(overlay), {path: ["# by hand", 'set_oob = "HAND"']})
            put(overlay, path, path.read_text(encoding="utf-8") + "more\n")
            self.assertEqual(gen46.lines_lost(overlay), {})

    def test_1946_writes_nothing_when_it_would_lose_lines(self):
        calls = []
        with patch.object(gen46, "main", lambda: calls.append(1)), redirect_stderr(StringIO()) as err:
            with patch.object(gen46, "lines_lost", lambda _o: {gen46.MOD_DIR / "x.txt": ["a = b"]}):
                self.assertEqual(gen46._cli([]), 1)
                self.assertEqual(len(calls), 1)  # the captured run only
                self.assertIn("mod/x.txt: 1 lines, e.g. a = b", err.getvalue())
                self.assertEqual(gen46._cli(["--accept-loss"]), 0)
            with patch.object(gen46, "lines_lost", lambda _o: {}):
                self.assertEqual(gen46._cli([]), 0)
        self.assertEqual(len(calls), 4)

    def test_pre1950_hash_ignores_1938(self):
        for name in sorted(self.listed)[:20]:
            text = read(gen46.MOD_STATES_DIR / name)
            with_block = insert_block(strip_1938_block(text), state_block(text), True)
            self.assertEqual(gen50.pre1950_sha256(with_block), gen50.pre1950_sha256(text), name)


if __name__ == "__main__":
    unittest.main()
