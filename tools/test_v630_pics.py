"""v6.3.0 placeholder-picture fix, part A: the event picture table and the hand-maintained event files.

    python -X utf8 tools/test_v630_pics.py
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import remap_placeholder_event_pictures as remap  # noqa: E402
from _paths import DEFAULT_GAME_DIR, HAS_GAME, HAS_STANDALONE, STANDALONE_DIR  # noqa: E402

MOD = remap.MOD_DIR
TABLE = remap.load_map()
HAND = TABLE["hand_maintained"]
PICTURE_LINE_RE = re.compile(r"^\s*picture\s*=\s*(\S+)", re.M)


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


class TestTable(unittest.TestCase):
    def test_hand_maintained_scope(self):
        self.assertEqual(len(HAND), 15)
        self.assertEqual(sum(len(v) for v in HAND.values()), 174)
        owned_elsewhere = {
            "events/DHGE_aus_events.txt", "events/DHGE_rt_events.txt",
            "events/DHGE_v550_act3_1975_1980_events.txt", "events/DHGE_v600_endings_events.txt",
            "events/DHGE_v600_graduation_events.txt",
        }
        self.assertFalse(owned_elsewhere & set(HAND))
        self.assertIn("events/DHGE_aus_events.txt", TABLE["keep_placeholder"])
        self.assertIn("events/DHGE_rt_events.txt", TABLE["generator_owned"])

    def test_every_entry_has_reason_and_fit(self):
        for _section, key, _pic in remap.iter_map_pictures(TABLE):
            self.assertTrue(key)
        for rel, events in HAND.items():
            for eid, entry in events.items():
                with self.subTest(event=eid):
                    self.assertTrue(entry["reason"].strip())
                    self.assertIn(entry["fit"], ("good", "fallback"))
                    self.assertNotEqual(entry["picture"], remap.PLACEHOLDER)

    def test_by_theme_sections_complete(self):
        bt = TABLE["by_theme"]
        self.assertEqual(sorted(bt["act3_1969_1980"]["events"]),
                         sorted(f"DHGE_v550_act3.{i}" for i in range(1, 37)))
        self.assertEqual(sorted(bt["endings_1980"]["events"]),
                         sorted(f"DHGE_v600_end.{i}" for i in range(1, 21)))
        self.assertEqual(sorted(bt["focus_graduation"]["events"]),
                         sorted(f"DHGE_v600_grad.{i}" for i in range(1, 25)))
        se = bt["superevents_121_144"]["entries"]
        self.assertEqual(sorted(se, key=int), [str(i) for i in range(121, 145)])
        for k, e in se.items():
            with self.subTest(se=k):
                self.assertTrue(e["sound"].startswith("EVENTSOUND_"))
                self.assertTrue(e["reason"].strip())
        # The 1930s stings the brief names must be gone from #121 (Zhenbao) and #140 (ping-pong diplomacy).
        self.assertNotEqual(se["121"]["sound"], "EVENTSOUND_Winter_War_Starts")
        self.assertNotEqual(se["140"]["sound"], "EVENTSOUND_Munich_Agreement")

    def test_events_in_table_exist_in_their_files(self):
        sections = {rel: list(ev) for rel, ev in HAND.items()}
        sections.update({rel: list(o["events"]) for rel, o in TABLE["generator_owned"].items()})
        for block in TABLE["by_theme"].values():
            if "events" in block:
                sections[block["file"]] = list(block["events"])
        for rel, ids in sections.items():
            text = _strip_comments((MOD / rel).read_text(encoding="utf-8-sig"))
            found = set(re.findall(r"^\s*id\s*=\s*([\w.\-]+)", text, re.M))
            with self.subTest(file=rel):
                self.assertFalse(set(ids) - found)

    @unittest.skipUnless(HAS_STANDALONE, "release_standalone not built here")
    def test_superevent_sounds_and_textures_exist(self):
        sounds: set[str] = set()
        for root in (MOD, STANDALONE_DIR):
            for fp in (root / "sound").rglob("*.asset"):
                sounds |= set(re.findall(r'name\s*=\s*"?(EVENTSOUND_\w+)', fp.read_text(encoding="utf-8", errors="replace")))
        se = TABLE["by_theme"]["superevents_121_144"]
        tex_dir = MOD / se["texture_dir"]
        for k, e in se["entries"].items():
            with self.subTest(se=k):
                self.assertIn(e["sound"], sounds)
                if e["texture"]:
                    self.assertTrue((tex_dir / e["texture"]).is_file())


class TestEventFiles(unittest.TestCase):
    def test_no_placeholder_left(self):
        for rel in HAND:
            with self.subTest(file=rel):
                self.assertNotIn(remap.PLACEHOLDER, (MOD / rel).read_text(encoding="utf-8-sig"))

    def test_files_match_table(self):
        for rel, events in HAND.items():
            text = (MOD / rel).read_text(encoding="utf-8-sig")
            got = {}
            for start, end, eid in remap.split_events(text):
                pics = PICTURE_LINE_RE.findall(_strip_comments(text[start:end]))
                if eid in events:
                    got[eid] = pics
            for eid, entry in events.items():
                with self.subTest(event=eid):
                    self.assertEqual(got.get(eid), [entry["picture"]])

    def test_every_picture_resolves(self):
        sprites = remap.index_sprites(DEFAULT_GAME_DIR if HAS_GAME else None)
        for rel in HAND:
            text = _strip_comments((MOD / rel).read_text(encoding="utf-8-sig"))
            for pic in PICTURE_LINE_RE.findall(text):
                if not HAS_GAME and pic.startswith("GFX_report_event_"):
                    continue
                with self.subTest(file=rel, picture=pic):
                    self.assertIn(pic, sprites)

    @unittest.skipUnless(HAS_GAME, "no game install here")
    def test_every_table_picture_resolves(self):
        sprites = remap.index_sprites(DEFAULT_GAME_DIR)
        for section, key, pic in remap.iter_map_pictures(TABLE):
            with self.subTest(section=section, key=key):
                self.assertIn(pic, sprites)

    def test_check_mode_passes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = remap.run(check=True)
        self.assertEqual(rc, 0, buf.getvalue())


class TestGeneratorOwned(unittest.TestCase):
    """DHGE_rt_events.txt is written by tools/build_v670_routes.py; its pictures come from the route table."""

    def test_route_table_matches_picture_table(self):
        import build_v670_routes as routes
        owned = TABLE["generator_owned"]["events/DHGE_rt_events.txt"]["events"]
        usa = next(r for r in routes.ALL_ROUTES if r["rid"] == "USA")
        self.assertEqual(usa["crisis_pic"], owned["DHGE_rt.101"]["picture"])
        self.assertEqual(usa["crisis_pic"], "GFX_report_USA_Capitol")
        self.assertNotIn(remap.PLACEHOLDER, {r["crisis_pic"] for r in routes.ALL_ROUTES})

    def test_rt_events_file_matches_table(self):
        text = (MOD / "events/DHGE_rt_events.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn(remap.PLACEHOLDER, text)
        owned = TABLE["generator_owned"]["events/DHGE_rt_events.txt"]["events"]
        got = {eid: PICTURE_LINE_RE.findall(_strip_comments(text[s:e])) for s, e, eid in remap.split_events(text)}
        for eid, entry in owned.items():
            with self.subTest(event=eid):
                self.assertEqual(got.get(eid), [entry["picture"]])

    def test_placeholder_only_in_its_home(self):
        users = set()
        for fp in MOD.rglob("*"):
            if fp.suffix.lower() in (".txt", ".gui", ".gfx", ".yml") and fp.is_file():
                if remap.PLACEHOLDER in fp.read_text(encoding="utf-8-sig", errors="replace"):
                    users.add(fp.relative_to(MOD).as_posix())
        self.assertEqual(users, {"events/DHGE_aus_events.txt", "interface/_Event_Pictures.gfx"})


class TestRemapText(unittest.TestCase):
    SAMPLE = (
        "add_namespace = X\r\n"
        "# picture = GFX_report_AUS_Anschluss_Vote in a comment\r\n"
        "country_event = {\r\n\tid = X.1\r\n\ttitle = X.1.t # a \"quoted\" { brace\r\n"
        "\tpicture = GFX_report_AUS_Anschluss_Vote\r\n"
        "\toption = { name = X.1.a country_event = { id = X.2 days = 1 } }\r\n}\r\n"
        "country_event = {\r\n\tid = X.2\r\n\tpicture = GFX_report_AUS_Anschluss_Vote\r\n}\r\n"
    )

    def test_only_mapped_placeholder_changes_and_crlf_kept(self):
        new, problems = remap.remap_text(self.SAMPLE, {"X.1": {"picture": "GFX_report_USA_Capitol"}}, "t")
        self.assertEqual(problems, ["t: X.2 uses GFX_report_AUS_Anschluss_Vote but is not in the table"])
        self.assertIn("\tid = X.1\r\n\ttitle = X.1.t # a \"quoted\" { brace\r\n\tpicture = GFX_report_USA_Capitol\r\n", new)
        self.assertEqual(new.count("GFX_report_AUS_Anschluss_Vote"), 2)  # the comment and X.2
        self.assertEqual(new.count("\r\n"), self.SAMPLE.count("\r\n"))

    def test_drift_and_missing_events_reported(self):
        text = self.SAMPLE.replace("GFX_report_AUS_Anschluss_Vote\r\n\toption", "GFX_report_GER_Reichstag\r\n\toption")
        mapping = {"X.1": {"picture": "GFX_report_USA_Capitol"}, "X.2": {"picture": "GFX_report_USA_Congress"},
                   "X.9": {"picture": "GFX_report_USA_Congress"}}
        _new, problems = remap.remap_text(text, mapping, "t")
        self.assertIn("t: X.1 picture is GFX_report_GER_Reichstag, the table says GFX_report_USA_Capitol", problems)
        self.assertIn("t: table event X.9 not found in the file", problems)

    def test_apply_is_idempotent(self):
        mapping = {"X.1": {"picture": "GFX_report_USA_Capitol"}, "X.2": {"picture": "GFX_report_USA_Congress"}}
        once, p1 = remap.remap_text(self.SAMPLE, mapping, "t")
        twice, p2 = remap.remap_text(once, mapping, "t")
        self.assertEqual((p1, p2), ([], []))
        self.assertEqual(once, twice)


if __name__ == "__main__":
    unittest.main(verbosity=1)
