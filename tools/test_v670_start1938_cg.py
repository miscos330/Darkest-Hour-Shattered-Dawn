"""The opening of the 1938 start: who sees it, how it ends, that the plot goes on behind it, and what its files look like.

The script is run by the interpreters of the 1938 tests (World of test_v650_start1938_state for the start, World of
test_v650_start1938_night for the queue and the clock). Files are checked by their bytes; nothing needs the game.
What only the game can show: whether the button gets the click and Esc, and what the shaders draw.
"""

from __future__ import annotations

import random
import re
import struct
import unittest
from pathlib import Path

from tools import test_v650_start1938_night as night
from tools import test_v650_start1938_state as state
from tools.pdx_parser import first_scalar, get_nodes, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
P = "DHGE_s38_cg_"
GUI = MOD / "interface/DHGE_s38_cg.gui"
GFX = MOD / "interface/DHGE_s38_cg.gfx"
SCRIPTED_GUI = MOD / "common/scripted_guis/DHGE_s38_cg_gui.txt"
SCRIPTED_LOC = MOD / "common/scripted_localisation/DHGE_s38_cg_loc.txt"
EFFECTS = MOD / "common/scripted_effects/DHGE_s38_cg_effects.txt"
LOC = {lang: MOD / f"localisation/{lang}/DHGE_s38_cg_l_{lang}.yml" for lang in ("english", "simp_chinese")}
SHADERS = MOD / "gfx/FX/DHGE_s38_cg"
TEXTURES = MOD / "gfx/interface/DHGE_s38_cg"
MUSIC = MOD / "music"

FLAG, DIRTY, SONG, CUT = P + "on", P + "dirty", P + "song", P + "out"
LATE = P + "late"  # the clock closed it, not the player: the first window says that time is running
BOOK = "show_dh_open_narratives_window"  # the book button of the top bar looks again when this changes
BUTTONS = (P + "catch", P + "esc")
LAYERS = [P + n for n in ("base", "p1", "p2", "p3", "p4", "p5", "p6", "text")]  # drawn in this order
SPRITES = ["GFX_" + n for n in LAYERS[:-1]] + ["GFX_" + P + n for n in ("p6_en", "text_cn", "text_en")]
MEGABYTE = 1024 * 1024
TEXTURE_BUDGET, SOUND_BUDGET = 15 * MEGABYTE, int(1.5 * MEGABYTE)
LARGEST_SCREEN = (7680, 4320)


def only(nodes: list):
    (node,) = nodes
    return node


def scripted_guis() -> list:
    """The pictures, and after them (so that it lies above) the window that takes the mouse."""
    pictures, catch = only(get_nodes(parse_file(SCRIPTED_GUI), "scripted_gui")).value
    return [pictures, catch]


def effect_of(button: str) -> list:
    return only(get_nodes(only(get_nodes(scripted_guis()[1].value, "effects")).value, button + "_click")).value


def exists(path: Path) -> bool:
    """Exactly this spelling: Windows would find the file under any other one too."""
    return path.is_file() and path.name in {p.name for p in path.parent.iterdir()}


# ---------------------------------------------------------------- script

class WhoSeesIt(unittest.TestCase):
    hook = state.TestStart.hook

    def test_only_a_human_germany_of_1938(self):
        for start in (state.S38, *state.OLD_STARTS):
            for ai in (False, True):
                w = self.hook(start=start, ai=ai)
                seen = start == state.S38 and not ai
                self.assertEqual((FLAG in w.flags, w.songs), (seen, [SONG] if seen else []), (start, ai))

    @staticmethod
    def flags_set(path: Path) -> list[str]:
        return [n.value for n in walk_nodes(parse_file(path)) if n.key == "set_country_flag" and P in str(n.value)]

    def test_nothing_else_starts_it(self):
        users: dict[str, set[str]] = {}
        for folder in ("common", "events", "history"):
            for path in sorted((MOD / folder).rglob("*.txt")):
                text = path.read_text(encoding="utf-8-sig", errors="replace")
                if P not in text:
                    continue
                for n in walk_nodes(parse_file(path)):
                    if n.key in ("set_country_flag", "scoped_play_song", "play_song") or n.key == P + "open_effect":
                        value = str(n.value) if isinstance(n.value, str) else str([x.value for x in n.value])
                        if P in value or n.key == P + "open_effect":
                            users.setdefault(n.key, set()).add(path.name)
        hook = "DHGE_zz_s38_night_on_actions.txt"
        clock = "DHGE_s38_ger_clock.txt"
        self.assertEqual(self.flags_set(MOD / "events" / clock), [LATE])
        self.assertEqual(self.flags_set(EFFECTS), [FLAG])
        self.assertEqual(users, {"set_country_flag": {EFFECTS.name, clock}, "scoped_play_song": {EFFECTS.name},
                                 P + "open_effect": {EFFECTS.name, hook}})

    def test_the_windows_ask_for_the_flag_and_a_human(self):
        """A window looks again only when the variable changes, so everything that touches the flag changes it."""
        for gui, window in zip(scripted_guis(), ("window", "catch_window")):
            self.assertEqual({n.key: n.value for n in only(get_nodes(gui.value, "visible")).value},
                             {"original_tag": "GER", "is_ai": "no", "DHGE_start_1938": "yes", "has_country_flag": FLAG})
            self.assertEqual((first_scalar(gui.value, "context_type"), first_scalar(gui.value, "dirty")), ("player_context", DIRTY))
            self.assertEqual(strip_quotes(first_scalar(gui.value, "window_name")), P + window)

    def test_the_book_button_hides_meanwhile(self):
        """It is a window of its own and lies above the opening. Its condition stays true for every human without the flag."""
        path = MOD / "common/scripted_guis/_Narratives_scripted_gui.txt"
        gui = only(get_nodes(only(get_nodes(parse_file(path), "scripted_gui")).value, "dh_open_narratives_window"))
        self.assertEqual(first_scalar(gui.value, "dirty"), BOOK)
        human, hidden = only(get_nodes(gui.value, "visible")).value
        self.assertEqual((human.key, human.value, hidden.key), ("is_ai", "no", "NOT"))
        self.assertEqual([(n.key, n.value) for n in hidden.value], [("has_country_flag", FLAG)])


class HowItEnds(unittest.TestCase):
    hook = state.TestStart.hook

    def test_a_click_or_esc_closes_it_and_opens_the_story(self):
        for button in BUTTONS:
            w = self.hook()
            self.assertEqual((w.calls, w.flags, w.vars[DIRTY], w.vars[BOOK]), ([], {FLAG}, 1, 1))
            w.run(effect_of(button))
            self.assertEqual((w.flags, w.songs), (set(), [SONG, CUT]))
            self.assertEqual([c[0] for c in w.calls], ["DHGE_s38_advance_effect"])
            self.assertGreater(w.vars[DIRTY], 1)
            self.assertEqual(w.vars[BOOK], 2)
            w.run(effect_of(button))
            self.assertEqual((len(w.songs), len(w.calls)), (2, 1), "a second click does nothing")


class TheNightBehindIt(unittest.TestCase):
    """A closed opening leaves exactly the night that test_v650_start1938_night plays against the approved text."""

    @staticmethod
    def luck(seed: int) -> dict[str, float]:
        rng = random.Random(seed)
        return {name: rng.random() for dice in night.DATA.dice.values() for name, _ in dice}

    def with_opening(self, seed: int) -> night.World:
        w = night.World(self.luck(seed))
        w.flags, w.globals, w.vars, w.shown = set(), set(), {"debt": 72}, set()
        w.serial = 0
        w.clock.clear()
        w.screen.clear()
        for effect in (P + "open_effect", "DHGE_s38_init_effect"):
            w.run(w.script.scripted(effect))
        self.assertEqual((w.screen, w.flags), ([], {FLAG}))
        return w

    @staticmethod
    def close(w: night.World) -> None:
        w.run(w.script.scripted(P + "close_effect"))

    def test_closed_at_once_it_changes_nothing(self):
        plain, w = night.World(self.luck(1)), self.with_opening(1)
        self.close(w)
        self.assertEqual((w.vars.pop(DIRTY), w.vars.pop(BOOK)), (2, 2))
        self.assertEqual((w.snapshot(), w.screen, w.hour), (plain.snapshot(), plain.screen, plain.hour))
        self.assertEqual(w.screen, ["DHGE_s38_ger.1"])

    def test_the_clock_closes_it_before_the_second_window(self):
        w = self.with_opening(1)
        w.tick()
        self.assertEqual((w.hour, w.screen), (3, ["DHGE_s38_ger.1"]))
        self.assertNotIn(FLAG, w.flags)
        self.assertNotIn("DHGE_s38_call_missed", w.globals)  # the first window decides it
        w.choose("DHGE_s38_ger.1", w.allowed("DHGE_s38_ger.1")[0])
        self.assertIn("DHGE_s38_call_missed", w.globals)
        self.assertEqual(w.screen, ["DHGE_s38_ger.2"])

    def test_the_first_window_warns_only_when_the_clock_closed_it(self):
        def page(w: night.World) -> str:
            return w.text(w.script.events["DHGE_s38_ger.1"]["desc"])

        hour, warning, *body = [night.DATA.events[0]["time"], *(x["text"] for x in night.DATA.events[0]["body"])]
        late = self.with_opening(1)
        late.tick()
        self.assertEqual((LATE in late.flags, page(late)), (True, "\n".join([hour, warning, *body])))
        closed = self.with_opening(1)
        self.close(closed)
        plain = night.World(self.luck(1))
        for w in (closed, plain):
            self.assertEqual(page(w), "\n".join([hour, *body]))
            w.tick()  # 11:00 with the first window still open
            self.assertEqual((w.hour, LATE in w.flags, page(w)), (3, False, "\n".join([hour, *body])))
        self.assertTrue(all(part in warning for part in ("先暂停", "9月29日四点以前", "中午十二点")))
        english = night.localisation("english")
        self.assertIn("[This.DHGE_s38_1_p1]", english["DHGE_s38_ger.1.d"])
        self.assertTrue(all(part in english["DHGE_s38_ger.1.p1"] for part in ("pause now", "before 4:00 on 29 September", "by noon")))

    def test_a_player_who_never_clicks_gets_the_same_night(self):
        for seed in range(300):
            plain, w = night.World(self.luck(seed)), self.with_opening(seed)
            for x in (plain, w):
                x.until(night.END)
            self.assertEqual((w.vars.pop(DIRTY), w.vars.pop(BOOK)), (2, 2))
            self.assertEqual((w.vars, w.flags, w.globals, w.settled),
                             (plain.vars, plain.flags | {LATE}, plain.globals, plain.settled), seed)
            self.assertNotIn(FLAG, w.flags)

    def test_no_way_of_playing_gets_stuck(self):
        for seed in range(1500):
            w, rng = self.with_opening(seed), random.Random(-seed - 1)
            patience = rng.random()
            if rng.random() < 0.5:
                self.close(w)
            while w.clock and w.clock[0][0] < night.END:
                live = [n for n in w.live() if n in w.script.events]
                if live and rng.random() < patience:
                    w.choose(live[0], rng.choice(w.allowed(live[0])))
                else:
                    w.tick()
            aborted = "DHGE_s38_plot_aborted" in w.globals or "DHGE_s38_outcome_abort" in w.flags
            self.assertEqual(w.settled, 0 if aborted else 1, seed)
            # The history line has no war over Czechoslovakia, so the borders are not drawn for it.
            self.assertEqual(w.calls.count("DHGE_s38_border_effect"), int("DHGE_s38_call_arrived" not in w.globals), seed)
            self.assertNotIn(FLAG, w.flags)


# ---------------------------------------------------------------- window

class Window(unittest.TestCase):
    """What only the game can show: whether the click arrives. In the probe it did for buttons in windows of their own only."""

    @classmethod
    def setUpClass(cls):
        cls.pictures, cls.catch = (n.value for n in only(get_nodes(parse_file(GUI), "guiTypes")).value)

    def elements(self, window) -> dict:
        return {strip_quotes(first_scalar(n.value, "name")): n for n in window if n.key in ("iconType", "buttonType")}

    def numbers(self, block, key: str) -> list[int]:
        return [int(n.value) for n in only(get_nodes(block, key)).value]

    def test_pictures_in_order_and_open_to_the_mouse(self):
        self.assertEqual([n.value for n in only(get_nodes(self.pictures, "size")).value], ["100%%", "100%%"])
        found = self.elements(self.pictures)
        self.assertEqual(list(found), LAYERS)
        for name, n in found.items():
            self.assertEqual((n.key, first_scalar(n.value, "alwaystransparent")), ("iconType", "yes"), name)
            self.assertIn(strip_quotes(first_scalar(n.value, "spriteType")), SPRITES)

    def test_the_whole_screen_is_one_button(self):
        size = self.numbers(self.catch, "size")
        self.assertTrue(all(a >= b for a, b in zip(size, LARGEST_SCREEN)))
        self.assertEqual((self.numbers(self.catch, "position"), first_scalar(self.catch, "orientation")), ([-x // 2 for x in size], "CENTER"))
        found = self.elements(self.catch)
        self.assertEqual({name: (n.key, self.numbers(n.value, "position"), self.numbers(n.value, "size")) for name, n in found.items()},
                         {P + "esc": ("buttonType", [0, 0], [1, 1]), P + "catch": ("buttonType", [0, 0], size)})
        for n in found.values():
            self.assertIsNone(first_scalar(n.value, "alwaystransparent"))

    def test_esc_is_not_on_the_large_button(self):
        """The game shows the shortcut beside the mouse on every button that has one."""
        self.assertEqual({name: first_scalar(n.value, "shortcut") for name, n in self.elements(self.catch).items()},
                         {P + "esc": "ESCAPE", P + "catch": None})

    def test_the_clock_of_every_picture_starts_with_the_window(self):
        """Only an element that is switched off gets its starting time then, so the film has to be the effect "Disable"."""
        gui = scripted_guis()[0]
        triggers = {n.key: [(x.key, x.value) for x in n.value] for n in only(get_nodes(gui.value, "triggers")).value}
        self.assertEqual(triggers, {n + "_click_enabled": [("always", "no")] for n in LAYERS})
        properties = {n.key: strip_quotes(first_scalar(n.value, "image")) for n in only(get_nodes(gui.value, "properties")).value}
        self.assertEqual(properties, {P + "p6": f"[This.{P}GetTitleLight]", P + "text": f"[This.{P}GetText]"})
        for path in sorted(SHADERS.glob("*.shader")):
            code = dict(re.findall(r"\bMainCode\s+(\w+)\s*\[\[(.*?)\]\]", path.read_text(encoding="utf-8"), flags=re.S))
            drawn = dict(re.findall(r'\bEffect\s+(\w+)\s*\{[^}]*PixelShader = "(\w+)"', path.read_text(encoding="utf-8")))
            film = path.stem != "base"  # the base is one colour, whatever the clock says
            self.assertEqual(["AnimationTime" in code[drawn[e]] for e in ("Up", "Down", "Disable", "Over")], [False, False, film, False], path.name)


# ---------------------------------------------------------------- texts

class Texts(unittest.TestCase):
    def test_both_languages(self):
        found = {}
        for lang, path in LOC.items():
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), path.name)
            text = raw.decode("utf-8-sig")
            self.assertNotIn("\u3007", text)
            first, *lines = text.splitlines()
            self.assertEqual(first, f"l_{lang}:")
            found[lang] = dict(re.fullmatch(r' (\w+):0 "([^"]*)"', line).groups() for line in lines)
        self.assertEqual(found["english"].keys(), found["simp_chinese"].keys())
        text, light = f"GFX_{P}text_en", f"GFX_{P}p6_en"  # a language without our texts shows the bare key: an English sprite
        self.assertLessEqual({text, light}, set(SPRITES))
        self.assertEqual({lang: (t[text], t[light]) for lang, t in found.items()},
                         {"english": (text, light), "simp_chinese": (f"GFX_{P}text_cn", f"GFX_{P}p6")})
        for song in (SONG, CUT):
            self.assertTrue(all(t.get(song) for t in found.values()), song)
        texts = {first_scalar(n.value, "name"): first_scalar(only(get_nodes(n.value, "text")).value, "localization_key")
                 for n in get_nodes(parse_file(SCRIPTED_LOC), "defined_text")}
        self.assertEqual(texts, {P + "GetText": text, P + "GetTitleLight": light})

    def test_encoding(self):
        files = [GUI, GFX, SCRIPTED_GUI, SCRIPTED_LOC, EFFECTS, *SHADERS.glob("*.shader")]
        for path in files:
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path.name)
            raw.decode("utf-8")


# ---------------------------------------------------------------- pictures

def sprites() -> dict[str, tuple[Path, Path]]:
    found = {}
    for n in only(get_nodes(parse_file(GFX), "spriteTypes")).value:
        name, texture, shader = (strip_quotes(first_scalar(n.value, k)) for k in ("name", "texturefile", "effectFile"))
        found[name] = MOD / texture, MOD / shader
    return found


def dds_problem(raw: bytes) -> str | None:
    """None for a file the game is known to read: classic header, DXT1, DXT5 or A8R8G8B8, one level, nothing left over."""
    if len(raw) < 128 or raw[:4] != b"DDS " or struct.unpack_from("<I", raw, 4)[0] != 124:
        return "no classic DDS header"
    height, width = struct.unpack_from("<2I", raw, 12)
    levels = struct.unpack_from("<I", raw, 28)[0]
    size, flags, code, bits, *masks = struct.unpack_from("<2I4s5I", raw, 76)
    if size != 32:
        return "bad pixel format"
    if width % 4 or height % 4 or not 0 < width <= 4096 or not 0 < height <= 4096:
        return f"{width} x {height}"
    if levels > 1:
        return f"{levels} levels"
    if flags & 4 and code in (b"DXT1", b"DXT5"):
        data = width * height // (2 if code == b"DXT1" else 1)
    elif flags & 0x41 == 0x41 and bits == 32 and masks == [0xFF0000, 0xFF00, 0xFF, 0xFF000000]:
        data = width * height * 4
    else:
        return f"format {code!r}, {bits} bits, masks {masks}"
    return None if len(raw) == 128 + data else f"{len(raw)} bytes, {128 + data} expected"


def renderer_problem(code: str) -> str | None:
    """The launcher also offers DirectX 9 and OpenGL. None for a pixel shader without the things known to break them:
    DirectX 9 may not read the position, OpenGL has neither round() of a vector nor pow() of a vector and a number."""
    code = re.sub(r"//[^\n]*", "", code)
    if "vPosition" in re.sub(r"#ifdef PDX_DIRECTX_11\b.*?#(?:else|endif)", "", code, flags=re.S):
        return "reads vPosition outside #ifdef PDX_DIRECTX_11"
    if re.search(r"\bround\s*\(", code):
        return "round()"
    for call in re.finditer(r"\bpow\s*\(", code):
        depth, end = 1, call.end()
        while depth:
            depth += {"(": 1, ")": -1}.get(code[end], 0)
            end += 1
        if re.search(r"\bfloat[234]\b|\.(?:xyz?|rgb)\b", code[call.end():end]):
            return "pow() of a vector: write exp2( e * log2( x ) )"
    return None


class Pictures(unittest.TestCase):
    def test_ten_sprites(self):
        found = sprites()
        self.assertEqual(list(found), SPRITES)
        for texture, shader in found.values():
            self.assertEqual((texture.parent, shader.parent), (TEXTURES, SHADERS))

    def test_the_header_check_refuses_what_it_should(self):
        def dds(width=8, height=4, levels=0, fmt=(32, 4, b"DXT1", 0, 0, 0, 0, 0), data=16) -> bytes:
            return (b"DDS " + struct.pack("<7I44x", 124, 0x1007, height, width, 0, 0, levels)
                    + struct.pack("<2I4s5I", *fmt) + bytes(20) + bytes(data))
        argb = (32, 0x41, bytes(4), 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000)
        self.assertIsNone(dds_problem(dds()))
        self.assertIsNone(dds_problem(dds(levels=1)))
        self.assertIsNone(dds_problem(dds(fmt=argb, data=128)))
        self.assertIsNone(dds_problem(dds(fmt=(32, 4, b"DXT5", 0, 0, 0, 0, 0), data=32)))
        for bad in (b"", b"RIFF" * 40, dds(width=6), dds(width=4100, data=4100 * 2), dds(levels=3), dds(data=8),
                    dds(fmt=(32, 4, b"DX10", 0, 0, 0, 0, 0)), dds(fmt=(32, 0x41, bytes(4), 32, 0xFF, 0xFF00, 0xFF0000, 0xFF000000), data=128)):
            self.assertIsNotNone(dds_problem(bad))

    def test_the_renderer_check_refuses_what_it_should(self):
        guarded = "#ifdef PDX_DIRECTX_11\nfloat2 p = v.vPosition.xy;\n#else\nfloat2 p = v.vTexCoord;\n#endif\n"
        self.assertIsNone(renderer_problem(guarded + "float k = pow( max( 1.0f - l, 0.0001f ), 1.5f ); // round( vPosition )"))
        for bad in ("p = v.vPosition.xy;", guarded + "p = v.vPosition.xy;", guarded.replace("v.vTexCoord", "v.vPosition.xy"),
                    "p = round( p );", "c = pow( max( k, 0.1f ), float3( 1.0f, 2.0f, 3.0f ) );", "c = pow( c.rgb, 2.4f );"):
            self.assertIsNotNone(renderer_problem(bad), bad)

    def test_textures(self):
        used = {texture for texture, _ in sprites().values()}
        for path in sorted(used):
            with self.subTest(texture=path.name):
                self.assertTrue(exists(path), "missing")
                self.assertIsNone(dds_problem(path.read_bytes()))
        there = set(TEXTURES.rglob("*")) if TEXTURES.is_dir() else set()
        self.assertEqual(sorted(p.name for p in there - used), [], "files nothing uses")
        self.assertLessEqual(sum(p.stat().st_size for p in there), TEXTURE_BUDGET)

    def test_shaders(self):
        used = {shader for _, shader in sprites().values()}
        for path in sorted(used):
            with self.subTest(shader=path.name):
                self.assertTrue(exists(path), "missing")
                text = path.read_text(encoding="utf-8")
                self.assertRegex(text, r'Includes\s*=\s*\{\s*"buttonstate\.fxh"')
                self.assertEqual(text.count("[["), text.count("]]"))
                script = re.sub(r"#[^\n]*", "", re.sub(r"\[\[.*?\]\]", "", text, flags=re.S))
                self.assertEqual(script.count("{"), script.count("}"))
                programs = set(re.findall(r"\bMainCode\s+(\w+)", script))
                effects = {name: dict(re.findall(r'(\w+)\s*=\s*"(\w+)"', body))
                           for name, body in re.findall(r"\bEffect\s+(\w+)\s*\{([^}]*)\}", script)}
                self.assertEqual(effects.keys(), {"Up", "Down", "Disable", "Over"})
                for name, parts in effects.items():
                    self.assertEqual(parts.keys(), {"VertexShader", "PixelShader"}, name)
                    self.assertLessEqual(set(parts.values()), programs, name)
                self.assertLessEqual(set(re.findall(r"\bIndex\s*=\s*(\d+)", script)), {"0"}, "one texture per sprite")
                for code in re.findall(r"\bMainCode\s+PixelShader\w*\s*\[\[(.*?)\]\]", text, flags=re.S):
                    self.assertIsNone(renderer_problem(code))
        there = set(SHADERS.rglob("*")) if SHADERS.is_dir() else set()
        self.assertEqual(sorted(p.name for p in there - used), [], "files nothing uses")


# ---------------------------------------------------------------- sound

class Sound(unittest.TestCase):
    def test_the_songs(self):
        """The one of the opening and the one that cuts it."""
        total = 0
        for name in (SONG, CUT):
            found = [(path, n) for path in sorted(MUSIC.rglob("*.asset")) for n in parse_file(path)
                     if n.key == "music" and strip_quotes(first_scalar(n.value, "name") or "") == name]
            self.assertEqual(len(found), 1, f"{name} is defined {len(found)} times")
            path, song = found[0]
            track = path.parent / strip_quotes(first_scalar(song.value, "file"))
            self.assertTrue(exists(track), track.name)
            raw = track.read_bytes()
            self.assertEqual(raw[:4], b"OggS")
            self.assertIn(b"vorbis", raw[:64])
            total += len(raw)
        self.assertLessEqual(total, SOUND_BUDGET)

    def test_never_in_rotation(self):
        for path in sorted(MUSIC.rglob("*.txt")):
            for n in get_nodes(parse_file(path), "music"):
                name = strip_quotes(first_scalar(n.value, "song") or "")
                if name.startswith(P):
                    chance = [(x.key, float(x.value)) for x in only(get_nodes(n.value, "chance")).value]
                    self.assertEqual(chance, [("factor", 0.0)], f"{path.name}: {name}")


if __name__ == "__main__":
    unittest.main()
