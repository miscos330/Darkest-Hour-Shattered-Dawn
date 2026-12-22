"""The 1946 and 1950 bookmark generators must reproduce every file of the released starts, byte for byte.

Everything runs against an in-memory overlay; nothing is written.
"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1946_bookmark as gen46
import build_1950_bookmark as gen50
from dhge_v630_gencheck import Overlay, capture_writes


def generate(overlay, *steps):
    with capture_writes(overlay), redirect_stdout(StringIO()):
        for step in steps:
            step()
    if overlay.refusals:
        raise AssertionError(overlay.refusals)
    return dict(overlay.files)


def lf(raw):
    return raw.replace(b"\r\n", b"\n")


class TechPack(unittest.TestCase):
    def test_rows(self):
        self.assertEqual(
            gen46.tech_pack("# Air", "Fighter 1936 1940 + CV_Fighter 1933 1936", "Support_Company"),
            "\tset_technology = {\n\t\t# Air\n\t\tCV_Fighter_1933 = 1\n\t\tFighter_1936 = 1\n"
            "\t\tCV_Fighter_1936 = 1\n\t\tFighter_1940 = 1\n\t\tSupport_Company = 1\n\t}",
        )


class Manifest(unittest.TestCase):
    def test_hashes_match_the_state_files(self):
        states = json.loads(gen46.MANIFEST_PATH.read_text(encoding="utf-8"))["states"]
        wrong = [rel for rel, row in states.items()
                 if row["base_sha256"] != gen46.pre1946_sha256((gen46.MOD_DIR / rel).read_text(encoding="utf-8-sig"))]
        self.assertEqual(wrong, [])


@unittest.skipUnless(gen46.BASE_STATES_DIR.is_dir(), "release_standalone is not built")
class RoundTrip(unittest.TestCase):
    def assert_on_disk(self, overlay, files):
        wrong = []
        for key, raw in files.items():
            path = overlay.display[key]
            disk = path.read_bytes() if path.is_file() else None
            if (raw is None) != (disk is None) or (raw is not None and lf(raw) != lf(disk)):
                wrong.append(path.name)
        self.assertEqual(wrong, [])

    def test_each_generator_alone_reproduces_the_disk(self):
        for gen in (gen46, gen50):
            with self.subTest(gen.__name__):
                overlay = Overlay()
                self.assert_on_disk(overlay, generate(overlay, gen.main))
                self.assertEqual(gen46.lines_lost(overlay), {})

    def test_the_chain_is_a_fixed_point(self):
        overlay = Overlay()
        first = generate(overlay, gen46.main, gen50.main)
        self.assert_on_disk(overlay, first)
        self.assertEqual(generate(overlay, gen46.main, gen50.main), first)

    def test_1946_manifest_does_not_depend_on_the_standalone_build(self):
        # A standalone build copies mod/ over these files, so their bytes change whenever a dated block does.
        before = generate(Overlay(), gen46.main)
        overlay = Overlay()
        for path in gen46.MOD_STATES_DIR.glob("*.txt"):
            overlay.put(gen46.BASE_STATES_DIR / path.name, path.read_bytes() + b"# rebuilt\n")
        after = generate(overlay, gen46.main)
        self.assertEqual({key: after[key] for key in before}, before)


if __name__ == "__main__":
    unittest.main()
