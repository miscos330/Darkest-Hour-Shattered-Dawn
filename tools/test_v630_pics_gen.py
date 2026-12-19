"""v6.3.0 placeholder-picture fix, part B: generator-owned event pictures, super-event sounds and the check_mod ratchet.

    python -X utf8 tools/test_v630_pics_gen.py
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod as cm  # noqa: E402
import dhge_v630_event_pictures as pics  # noqa: E402
from _paths import DEFAULT_GAME_DIR, HAS_GAME, HAS_STANDALONE, STANDALONE_DIR  # noqa: E402

MOD = PROJECT_ROOT / "mod"
TABLE = pics.load_map()
PLACEHOLDER = pics.PLACEHOLDER
ENDINGS = "events/DHGE_v600_endings_events.txt"
GRADUATION = "events/DHGE_v600_graduation_events.txt"
SE_EFFECTS = "common/scripted_effects/DHGE_v600_superevents_effects.txt"
SE_SOUND_RE = re.compile(r'check_variable = \{ DHGE_se_id = (\d+) \} \} scoped_sound_effect = "(EVENTSOUND_\w+)"')


def event_pictures(rel: str) -> dict[str, list[str]]:
    """Event id -> picture values of each top-level event in a mod file."""
    out: dict[str, list[str]] = {}
    for ev in cm.parse_file(MOD / rel):
        eid = cm.first_scalar(cm.children_of(ev), "id")
        if eid:
            out[eid] = [cm.strip_quotes(str(c.value)) for c in cm.children_of(ev) if c.key == "picture"]
    return out


def run_quiet(fn, *args) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = fn(*args)
    return rc, buf.getvalue()


class TestGeneratorsUseTheTable(unittest.TestCase):
    def test_generators_name_no_placeholder(self):
        for name in ("build_v600_finale.py", "graduate_v600_all_focuses.py"):
            src = (SCRIPT_DIR / name).read_text(encoding="utf-8")
            with self.subTest(generator=name):
                self.assertNotIn(PLACEHOLDER, src)
                self.assertNotIn("VERIFIED_PIC", src)
                self.assertNotRegex(src, r'"EVENTSOUND_\w+"', "super-event sounds come from the table")

    def test_endings_follow_table(self):
        want = {eid: [e["picture"]] for eid, e in TABLE["by_theme"]["endings_1980"]["events"].items()}
        self.assertEqual(event_pictures(ENDINGS), want)

    def test_graduation_follows_table(self):
        want = {eid: [e["picture"]] for eid, e in TABLE["by_theme"]["focus_graduation"]["events"].items()}
        self.assertEqual(event_pictures(GRADUATION), want)

    def test_superevent_sounds_follow_table(self):
        text = (MOD / SE_EFFECTS).read_text(encoding="utf-8-sig")
        got = {int(k): v for k, v in SE_SOUND_RE.findall(text)}
        want = {int(k): e["sound"] for k, e in TABLE["by_theme"]["superevents_121_144"]["entries"].items()}
        self.assertEqual(got, want)
        # The 1930s stings are gone from the Cold War super events the table re-scored.
        self.assertEqual(got[121], "EVENTSOUND_SOV_CHI_Intervention_Start")
        self.assertNotIn("EVENTSOUND_Munich_Agreement", text)
        self.assertNotIn("EVENTSOUND_Winter_War_Starts", text)

    def test_generated_files_keep_lf(self):
        for rel in (ENDINGS, GRADUATION, SE_EFFECTS):
            with self.subTest(file=rel):
                self.assertNotIn(b"\r\n", (MOD / rel).read_bytes())

    def test_finale_check_passes(self):
        import build_v600_finale as gen

        rc, out = run_quiet(gen._cli, ["--check"])
        self.assertEqual(rc, 0, out)
        self.assertIn("9 identical, 0 not reproduced", out)

    def test_graduation_check_passes(self):
        import graduate_v600_all_focuses as gen

        rc, out = run_quiet(gen._cli, ["--check"])
        self.assertEqual(rc, 0, out)
        self.assertIn("0 not reproduced", out)


class TestLookupsFailClosed(unittest.TestCase):
    def _table(self) -> dict:
        return json.loads(json.dumps(TABLE))

    def test_missing_or_extra_event_raises(self):
        ids = [f"DHGE_v600_end.{i}" for i in range(1, 21)]
        self.assertEqual(len(pics.theme_pictures("endings_1980", ids, self._table())), 20)
        with self.assertRaises(pics.PictureMapError):
            pics.theme_pictures("endings_1980", ids + ["DHGE_v600_end.21"], self._table())
        with self.assertRaises(pics.PictureMapError):
            pics.theme_pictures("endings_1980", ids[:-1], self._table())
        with self.assertRaises(pics.PictureMapError):
            pics.theme_pictures("no_such_theme", ids, self._table())

    def test_placeholder_or_bad_value_raises(self):
        t = self._table()
        t["by_theme"]["focus_graduation"]["events"]["DHGE_v600_grad.3"]["picture"] = PLACEHOLDER
        with self.assertRaises(pics.PictureMapError):
            pics.theme_pictures("focus_graduation", [f"DHGE_v600_grad.{i}" for i in range(1, 25)], t)
        t = self._table()
        t["by_theme"]["superevents_121_144"]["entries"]["130"]["sound"] = "focus_event_sound"
        with self.assertRaises(pics.PictureMapError):
            pics.superevent_sounds(list(range(121, 145)), t)
        with self.assertRaises(pics.PictureMapError):
            pics.superevent_sounds(list(range(121, 146)), self._table())


class TestSoundAssets(unittest.TestCase):
    def test_index_follows_soundeffect_to_audio(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "sound" / "event_sounds").mkdir(parents=True)
            (root / "sound" / "event_sounds" / "a.wav").write_bytes(b"RIFF0000")
            (root / "sound" / "event_sounds" / "empty.wav").write_bytes(b"")
            (root / "sound" / "x.asset").write_text(
                'sound = { name = "A" file = "event_sounds/a.wav" }\n'
                'sound = { name = "E" file = "event_sounds/empty.wav" }\n'
                "# soundeffect = { name = EVENTSOUND_Commented sounds = { sound = A } }\n"
                "soundeffect = {\n\tname = EVENTSOUND_Good\n\tvolume = 0.8\n\tsounds = {\n\t\tsound = A\n\t}\n}\n"
                "soundeffect = { name = EVENTSOUND_Empty sounds = { sound = E } }\n"
                "soundeffect = { name = EVENTSOUND_Dangling sounds = { sound = Nope } }\n",
                encoding="utf-8",
            )
            bad = pics.unresolved_sound_effects(
                ["EVENTSOUND_Good", "EVENTSOUND_Empty", "EVENTSOUND_Dangling", "EVENTSOUND_Commented"], [root]
            )
        self.assertEqual(bad, [
            "EVENTSOUND_Empty: sound E audio file empty.wav is empty",
            "EVENTSOUND_Dangling: sound Nope has no audio file",
            "EVENTSOUND_Commented: no soundeffect block",
        ])

    @unittest.skipUnless(HAS_STANDALONE, "release_standalone not built here")
    def test_live_superevent_sounds_play_a_file(self):
        roots = [DEFAULT_GAME_DIR, STANDALONE_DIR, MOD] if HAS_GAME else [STANDALONE_DIR, MOD]
        text = (MOD / SE_EFFECTS).read_text(encoding="utf-8-sig")
        names = sorted({v for _k, v in SE_SOUND_RE.findall(text)})
        self.assertEqual(len(names), len(set(e["sound"] for e in TABLE["by_theme"]["superevents_121_144"]["entries"].values())))
        self.assertEqual(pics.unresolved_sound_effects(names, roots), [])


class TestPlaceholderRatchet(unittest.TestCase):
    def _mod(self, td: str, files: dict[str, str]) -> Path:
        mod = Path(td) / "mod"
        for rel, text in files.items():
            (mod / rel).parent.mkdir(parents=True, exist_ok=True)
            (mod / rel).write_text(text, encoding="utf-8")
        return mod

    def test_items_skip_home_file_and_comments(self):
        ev = "country_event = {{ id = {eid} picture = {pic} }}\n"
        with tempfile.TemporaryDirectory() as td:
            mod = self._mod(td, {
                "events/DHGE_aus_events.txt": ev.format(eid="aus.1", pic=PLACEHOLDER),
                "events/x.txt": "# picture = " + PLACEHOLDER + "\n" + ev.format(eid="x.1", pic=PLACEHOLDER)
                + ev.format(eid="x.2", pic="GFX_report_USA_Capitol")
                + "country_event = { id = x.3 picture = { trigger = { tag = GER } picture = " + PLACEHOLDER + " }"
                + " picture = " + PLACEHOLDER + " }\n",
                "events/sub/y.txt": ev.format(eid="y.1", pic=PLACEHOLDER),
                "common/scripted_effects/z.txt": "z_effect = { country_event = { id = x.1 } }\n",
                "interface/w.gfx": 'spriteTypes = { spriteType = { name = "' + PLACEHOLDER + '" } }\n',
            })
            items = cm._v630_placeholder_picture_items(mod)
        self.assertEqual(items, [
            "events/sub/y.txt: y.1",
            "events/x.txt: x.1",
            "events/x.txt: x.3",
            "events/x.txt: x.3 (2)",
        ])

    def test_live_count_equals_baseline(self):
        base = json.loads((PROJECT_ROOT / cm.V660_BASELINE_REL).read_text(encoding="utf-8"))["metrics"]
        self.assertIn("event_picture_placeholder", base)
        rec = base["event_picture_placeholder"]
        self.assertEqual(rec["count"], len(rec["items"]))
        live = cm._v630_placeholder_picture_items(MOD)
        # The ratchet sits at the live list: a fixed picture lowers the baseline in the same change, so the
        # recorded debt never hides room for new placeholders.
        self.assertEqual(live, rec["items"])
        self.assertEqual(len(live), rec["count"])
        for rel in (ENDINGS, GRADUATION):
            self.assertFalse([x for x in live if x.startswith(rel)], rel)
        # Every hand-maintained file from part A stays clean too.
        for rel in TABLE["hand_maintained"]:
            self.assertFalse([x for x in live if x.startswith(rel + ":")], rel)

    def test_rise_above_baseline_is_an_error(self):
        base = {"metrics": {"event_picture_placeholder": {"count": 1, "items": ["events/a.txt: a.1"]}}}
        self.assertEqual(cm._v660_compare_baseline({"event_picture_placeholder": ["events/a.txt: a.1"]}, base), [])
        errs = cm._v660_compare_baseline({"event_picture_placeholder": ["events/a.txt: a.1", "events/b.txt: b.1"]}, base)
        self.assertEqual(len(errs), 1)
        self.assertIn("events/b.txt: b.1", errs[0])

    def test_metric_is_part_of_debt_items(self):
        src = (SCRIPT_DIR / "check_mod.py").read_text(encoding="utf-8")
        self.assertIn('out["event_picture_placeholder"] = _v630_placeholder_picture_items(mod_dir)', src)
        self.assertIn("errors.extend(check_v630_event_picture_sprites(mod_dir, game_dir, dh_dir))", src)


class TestEventPictureSprites(unittest.TestCase):
    def _tree(self, td: str) -> tuple[Path, Path, Path]:
        game, base, mod = (Path(td) / n for n in ("game", "base", "mod"))
        for root, gfx in (
            (game, {"interface/eventpictures.gfx": ("GFX_vanilla_ok", "gfx/v.dds"), "interface/shadowed.gfx": ("GFX_vanilla_shadowed", "gfx/v.dds")}),
            (base, {"interface/base.gfx": ("GFX_base_ok", "gfx/b.dds")}),
            (mod, {"interface/shadowed.gfx": ("GFX_mod_notex", "gfx/missing.dds")}),
        ):
            for rel, (name, tex) in gfx.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(f'spriteTypes = {{\n\tspriteType = {{\n\t\tname = "{name}"\n\t\ttexturefile = "{tex}"\n\t}}\n}}\n', encoding="utf-8")
        for root, tex in ((game, "gfx/v.dds"), (base, "gfx/b.dds")):
            (root / tex).parent.mkdir(parents=True, exist_ok=True)
            (root / tex).write_bytes(b"DDS ")
        (mod / "events" / "sub").mkdir(parents=True)
        (mod / "events" / "a.txt").write_text(
            "country_event = { id = a.1 picture = GFX_vanilla_ok }\n"
            "country_event = { id = a.2 picture = GFX_base_ok }\n"
            "country_event = { id = a.3 picture = GFX_vanilla_shadowed }\n"
            "country_event = { id = a.4 picture = { trigger = { tag = GER } picture = GFX_nowhere } picture = GFX_vanilla_ok }\n"
            "country_event = { id = a.5 picture = GFX_mod_notex\n"
            "\toption = { create_country_leader = { name = X picture = GFX_leader_not_checked } } }\n",
            encoding="utf-8",
        )
        (mod / "events" / "sub" / "b.txt").write_text("news_event = { id = b.1 picture = \"GFX_typo\" }\n", encoding="utf-8")
        return game, base, mod

    def test_errors_name_event_and_reason(self):
        with tempfile.TemporaryDirectory() as td:
            game, base, mod = self._tree(td)
            errs = cm.check_v630_event_picture_sprites(mod, game, base)
        self.assertEqual(errs, [
            "[event-picture-sprite] events/a.txt:3: a.3 picture 'GFX_vanilla_shadowed' is not a registered sprite",
            "[event-picture-sprite] events/a.txt:4: a.4 picture 'GFX_nowhere' is not a registered sprite",
            "[event-picture-sprite] events/a.txt:5: a.5 picture 'GFX_mod_notex' texture gfx/missing.dds is missing",
            "[event-picture-sprite] events/sub/b.txt:1: b.1 picture 'GFX_typo' is not a registered sprite",
        ])

    def test_needs_game_and_base(self):
        with tempfile.TemporaryDirectory() as td:
            game, base, mod = self._tree(td)
            self.assertEqual(cm.check_v630_event_picture_sprites(mod, None, base), [])
            self.assertEqual(cm.check_v630_event_picture_sprites(mod, game, Path(td) / "nowhere"), [])

    @unittest.skipUnless(HAS_GAME and HAS_STANDALONE, "needs the game install and release_standalone")
    def test_live_event_pictures_resolve(self):
        self.assertEqual(cm.check_v630_event_picture_sprites(MOD, DEFAULT_GAME_DIR, STANDALONE_DIR), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
