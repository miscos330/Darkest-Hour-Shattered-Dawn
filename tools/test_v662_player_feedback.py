"""Faults that players showed in ten screenshots of v6.6.1 (December 2026), so that they do not come back.

Cold War doctrines in 1933, raw technology keys, wrong or missing pictures and double rows in the designer, "Type 0",
focuses under focuses that are not their prerequisite, a nameless country, a button over other buttons, a line through
the division list. Everything is read from mod/; no game is needed.
"""

from __future__ import annotations

import re
import unittest
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from unittest import mock

from tools import check_mod as cm
from tools._paths import DEFAULT_GAME_DIR, HAS_GAME
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
LANGUAGES = ("simp_chinese", "english")
IDEOLOGIES = ("fascist", "authoritarian", "democratic", "socialist", "communist")
LOC_LINE = re.compile(r'^\s*([\w.\-|]+):\d*\s*"(.*)"', re.M)


@lru_cache(maxsize=None)
def texts(language: str, replace_only: bool = False) -> dict[str, str]:
    """Key -> text; files in replace/ win."""
    plain, strong = {}, {}
    for path in sorted((MOD / "localisation" / language).rglob("*.yml")):
        target = strong if "replace" in path.parts else plain
        target.update(LOC_LINE.findall(path.read_text(encoding="utf-8-sig")))
    return strong if replace_only else plain | strong


def value(node, key):
    return first_scalar(children_of(node), key)


class Texts(unittest.TestCase):
    def test_our_added_texts_stand_nowhere_else(self):
        """Outside replace/ only one of two texts with the same key is shown; check_mod passes over promoted base files."""
        for language in LANGUAGES:
            where = defaultdict(list)
            for path in sorted((MOD / "localisation" / language).rglob("*.yml")):
                if "replace" not in path.parts:
                    for key, _text in LOC_LINE.findall(path.read_text(encoding="utf-8-sig")):
                        where[key].append(path.name)
            self.assertGreater(sum(files[0].startswith("DHGE_v662_") for files in where.values()), 1000)
            double = {key: files for key, files in where.items() if len(files) > 1 and any(f.startswith("DHGE_v662_") for f in files)}
            self.assertEqual(double, {}, language)


# ---------------------------------------------------------------- doctrines
# First day on which a doctrine is shown. The first group can be chosen from that day on; the second needs its technology.
DATED = {
    "dhge_subdoc_deep_armored_echelon": 1942, "dhge_subdoc_airland_transition": 1943,
    "dhge_subdoc_airmobile_vanguard": 1946, "dhge_subdoc_cw_pacification_coin": 1946,
    "dhge_subdoc_active_defense_airland": 1952, "dhge_subdoc_pentomic_battlefield": 1956,
    "dhge_subdoc_airmobile_close_support": 1950, "dhge_subdoc_supersonic_interceptor_grid": 1954,
    "dhge_subdoc_strategic_triad_deterrence": 1955,
    "dhge_subdoc_nuclear_hunter_killer": 1950, "dhge_subdoc_missile_battle_group": 1952,
    "dhge_subdoc_nuclear_carrier_strike_group": 1956, "dhge_subdoc_ssbn_bastion_patrol": 1960,
    "dhge_subdoc_heliborne_vertical_envelopment": 1946, "dhge_subdoc_strategic_special_recon": 1948,
    "dhge_subdoc_heliborne_air_assault": 1955,
}
BY_TECHNOLOGY = {
    "dhge_subdoc_wild_weasel_sead", "dhge_subdoc_awacs_bvr_network", "dhge_subdoc_armored_cas_tankbusters",
    "dhge_subdoc_stealth_deep_strike", "dhge_subdoc_airland_battle", "dhge_subdoc_operational_maneuver_group",
    "dhge_subdoc_mechanized_desert_storm", "dhge_subdoc_asymmetric_coin_grid", "dhge_subdoc_aegis_carrier_bastion",
    "dhge_subdoc_arctic_ssbn_bastion", "dhge_subdoc_counter_terror_direct_action", "dhge_subdoc_spetsnaz_deep_interdiction",
    "air_cavalry",
}


def shown(nodes, today: tuple[int, int, int], techs=frozenset(), dlc: bool = True) -> bool:
    """Whether a condition holds; one that this small model does not know stops the test."""
    def one(node) -> bool:
        kids = children_of(node)
        if node.key == "always":
            return node.value == "yes"
        if node.key == "date":
            day = tuple(map(int, node.value.split(".")))[:3]
            return today > day if node.op == ">" else today < day
        if node.key == "has_dlc":
            return dlc
        if node.key == "has_tech":
            return node.value in techs
        if node.key == "OR":
            return any(map(one, kids))
        if node.key == "AND":
            return all(map(one, kids))
        if node.key == "NOT":
            return not any(map(one, kids))
        raise AssertionError(f"line {node.line}: unknown condition {node.key}")
    return all(map(one, nodes))


class Doctrines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {n.key: n for path in sorted((MOD / "common/doctrines/subdoctrines").rglob("*.txt")) for n in parse_file(path)}

    def part(self, name, key):
        return [c for block in get_nodes(children_of(self.docs[name]), key) for c in children_of(block)]

    def technology(self, name):
        technology, = {n.value for n in walk_nodes(self.part(name, "available")) if n.key == "has_tech"}
        return technology

    def test_dated_doctrines_open_on_new_years_day(self):
        for name, year in DATED.items():
            for part in ("visible", "available"):
                with self.subTest(name, part=part):
                    condition = self.part(name, part)
                    self.assertTrue(condition)
                    self.assertFalse(shown(condition, (year - 1, 12, 31)))
                    self.assertTrue(shown(condition, (year, 1, 1)))

    def test_doctrines_of_a_technology_stay_hidden_until_it_can_be_known(self):
        for name in sorted(BY_TECHNOLOGY):
            with self.subTest(name):
                technology = self.technology(name)
                year = int(re.search(r"\d{4}$", technology)[0])
                visible = self.part(name, "visible")
                for start in ((1933, 1, 1), (1938, 9, 28), (year - 1, 12, 31)):
                    self.assertFalse(shown(visible, start), start)
                    self.assertTrue(shown(visible, start, {technology}), start)
                self.assertTrue(shown(visible, (year, 1, 1)))

    def test_no_own_doctrine_without_a_lock_names_a_later_weapon(self):
        """A new doctrine of this mod with a Cold War subject has to be listed above."""
        late = re.compile("导弹|喷气|核潜艇|核动力|直升机|原子|超音速|预警机")
        for name in self.docs:
            title = texts("simp_chinese").get(value(self.docs[name], "name") or name, "")
            if late.search(title):
                self.assertIn(name, DATED.keys() | BY_TECHNOLOGY, title)

    def test_every_track_keeps_choices_in_every_start(self):
        for dlc in (True, False):
            for start in ((1933, 1, 1), (1938, 9, 28), (1946, 1, 1), (1950, 1, 1)):
                left = defaultdict(int)
                for name, node in self.docs.items():
                    if value(node, "track"):
                        left[value(node, "track")] += shown(self.part(name, "visible"), start, dlc=dlc)
                self.assertGreaterEqual(len(left), 10)
                for track, count in left.items():
                    self.assertGreaterEqual(count, 3, (track, start, dlc))


# ---------------------------------------------------------------- technology window
class TechnologyWindow(unittest.TestCase):
    GUI = MOD / "interface/countrytechtreeview.gui"

    def test_every_technology_has_a_name_and_a_description(self):
        techs = {n.key for path in (MOD / "common/technologies").glob("*.txt")
                 for block in parse_file(path) if block.key == "technologies" for n in children_of(block) if isinstance(n.value, list)}
        self.assertGreater(len(techs), 750)
        for language in LANGUAGES:
            known = texts(language)
            self.assertEqual(sorted(t for t in techs if not known.get(t)), [], language)
            self.assertEqual(sorted(t for t in techs if not known.get(t + "_desc")), [], language)

    def test_the_two_nameless_categories_have_a_name(self):
        for language in LANGUAGES:
            for name in ("tank_anti_air", "maintenance_company_tech"):
                self.assertTrue(texts(language).get(name), (language, name))

    def test_research_button_is_a_text_key(self):
        button, = [n for n in walk_nodes(parse_file(self.GUI)) if isinstance(n.value, list) and strip_quotes(value(n, "name") or "") == "research_has_MIO"]
        label = {strip_quotes(n.value) for n in walk_nodes([button]) if n.key.lower() in ("text", "buttontext") and isinstance(n.value, str)} - {""}
        self.assertEqual(label, {"DHGE_TECHUI_RESEARCH_BTN"})
        self.assertEqual([texts(language)["DHGE_TECHUI_RESEARCH_BTN"] for language in LANGUAGES], ["研究", "Research"])

    def test_a_delayed_tooltip_has_a_normal_one_beside_it(self):
        """Alone it stays pending and then appears over the next element."""
        alone = [f"{path.name}:{n.line}" for path in sorted((MOD / "interface").glob("*.gui")) for n in walk_nodes(parse_file(path))
                 if isinstance(n.value, list) and {c.key for c in n.value if c.key} & {"pdx_tooltip", "pdx_tooltip_delayed"} == {"pdx_tooltip_delayed"}]
        self.assertEqual(alone, [])


    @unittest.skipUnless(HAS_GAME, "needs the original game's texts")
    def test_windows_use_no_text_that_our_files_hide(self):
        """A mod file with the path of an original file replaces it whole, with every text we did not take over."""
        for language in LANGUAGES:
            hidden = set()
            for path in (DEFAULT_GAME_DIR / "localisation" / language).rglob("*.yml"):
                if (MOD / path.relative_to(DEFAULT_GAME_DIR)).is_file():
                    hidden |= {key for key, _ in LOC_LINE.findall(path.read_text(encoding="utf-8-sig"))}
            self.assertIn("helicopter_equipment_desc", hidden)
            hidden -= set(texts(language))
            used = {strip_quotes(n.value): f"{path.name}:{n.line}" for path in sorted((MOD / "interface").rglob("*.gui")) for n in walk_nodes(parse_file(path))
                    if n.key and n.key.lower() in ("text", "buttontext", "pdx_tooltip", "pdx_tooltip_delayed") and isinstance(n.value, str)}
            self.assertEqual({key: place for key, place in used.items() if key in hidden}, {}, language)


# ---------------------------------------------------------------- designer
@lru_cache(maxsize=None)
def sprites() -> dict[str, str]:
    """Picture name -> file, from every .gfx of the mod."""
    found = {}
    for path in sorted((MOD / "interface").rglob("*.gfx")):
        for node in walk_nodes(parse_file(path)):
            if isinstance(node.value, list) and node.key and node.key.lower() in ("spritetype", "corneredtilespritetype"):
                fields = {c.key.lower(): strip_quotes(c.value) for c in node.value if c.key and isinstance(c.value, str)}
                if "name" in fields and "texturefile" in fields:
                    found[fields["name"]] = re.sub(r"[\\/]+", "/", fields["texturefile"])
    return found


@lru_cache(maxsize=None)
def equipment() -> dict[str, dict[str, str]]:
    return {n.key: {key: value(n, key) for key in ("archetype", "parent", "is_archetype")}
            for path in sorted((MOD / "common/units/equipment").glob("*.txt"))
            for block in parse_file(path) if block.key == "equipments" for n in children_of(block)}


@lru_cache(maxsize=None)
def unlocked_by() -> dict[str, list[str]]:
    result = defaultdict(list)
    for path in sorted((MOD / "common/technologies").glob("*.txt")):
        for block in parse_file(path):
            for tech in children_of(block):
                for kinds in get_nodes(children_of(tech), "enable_equipments"):
                    for kind in children_of(kinds):
                        result[kind.key or kind.value].append(tech.key)
    return dict(result)


@lru_cache(maxsize=None)
def parent_technology() -> dict[str, str]:
    """Technology listed under sub_technologies -> the one that lists it."""
    result = {}
    for path in sorted((MOD / "common/technologies").glob("*.txt")):
        for block in parse_file(path):
            for tech in children_of(block):
                for listed in get_nodes(children_of(tech), "sub_technologies"):
                    for child in children_of(listed):
                        result.setdefault(child.key or child.value, tech.key)
    return result


@lru_cache(maxsize=None)
def culture(tag: str) -> str:
    """graphical_culture_2d of a country; pictures of technologies are also looked for under this name."""
    homes = {p.name.lower(): p for p in (MOD / "common/countries").glob("*.txt")}
    for path in sorted((MOD / "common/country_tags").glob("*.txt")):
        for node in parse_file(path):
            if node.key == tag and (home := homes.get(strip_quotes(node.value).rpartition("/")[2].lower())):
                return next((strip_quotes(n.value) for n in parse_file(home) if n.key == "graphical_culture_2d"), "")
    return ""


def picture(kind: str, tag: str) -> str | None:
    """As read from hoi4.exe 1.20.2: the type and its archetype; for each of them, if exactly one technology unlocks it,
    that technology and the one it is a sub-technology of; then the parent type."""
    seen = set()
    while kind and kind not in seen:
        seen.add(kind)
        archetype = equipment()[kind]["archetype"]
        for name in filter(None, (kind, archetype)):
            for sprite in (f"GFX_{tag}_{name}_medium", f"GFX_{name}_medium"):
                if sprite in sprites():
                    return sprite
        for name in filter(None, (kind, archetype)):
            techs = unlocked_by().get(name, [])
            for tech in filter(None, (techs[0], parent_technology().get(techs[0])) if len(techs) == 1 else ()):
                for sprite in (f"GFX_{tag}_{tech}_medium", f"GFX_{culture(tag)}_{tech}_medium", f"GFX_{tech}_medium"):
                    if sprite in sprites():
                        return sprite
        kind = equipment()[kind]["parent"]
        if kind not in equipment():
            return None
    return None


class Designer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tags = sorted({n.key for path in (MOD / "common/country_tags").glob("*.txt") for n in parse_file(path) if re.fullmatch("[A-Z][A-Z0-9]{2}", n.key or "")})
        cls.types = sorted(name for name, fields in equipment().items() if re.search(r"^dhge_.*_diy_\d{4}$", name) and fields["is_archetype"] != "yes")

    def test_every_type_finds_a_picture_for_every_country(self):
        self.assertGreaterEqual(len(self.types), 97)
        self.assertGreater(len(self.tags), 400)
        used = defaultdict(set)
        for kind in self.types:
            for tag in self.tags:
                used[picture(kind, tag)].add(kind)
        self.assertNotIn(None, used, used.get(None))
        files = {sprites()[name] for name in used}
        missing = {f for f in files if not (MOD / f).is_file() and not (HAS_GAME and (DEFAULT_GAME_DIR / f).is_file())}
        self.assertEqual(sorted(missing) if HAS_GAME else [], [])

    def test_carrier_attackers_keep_the_pictures_of_their_country(self):
        """Their technology is a sub-technology without a picture of its own, so the one of the land attacker shows.
        A general sprite for the type would put an American aircraft before all of them."""
        for year, wanted in {1933: ("GER_Hs123", "ENG_Hart", "JAP_Ki30"), 1936: ("GER_Ju87", "ENG_Shark", "JAP_Ki32"), 1943: ("GER_Hs129", None, "JAP_Ki66")}.items():
            for tag, name in zip(("GER", "ENG", "JAP"), wanted):
                if name:
                    self.assertEqual(sprites()[picture(f"CV_Attacker_equipment_{year}", tag)].rpartition("/")[2], f"{name}.dds")

    def test_no_colour_drawing_stands_among_the_photographs(self):
        from tools import build_v662_designer_photos as photos
        drawings = {f"gfx/interface/technologies/{name}" for name in photos.PICTURES}
        shown_now = {sprites()[picture(kind, tag)] for kind in self.types for tag in self.tags}
        self.assertEqual(shown_now & drawings, set())
        self.assertLess({f"gfx/interface/technologies/{target}" for target, *_ in photos.PICTURES.values()}, shown_now)
        self.assertEqual(photos.main(["--check"]), 0)

    def test_a_real_type_does_not_name_a_vehicle_of_another_shape(self):
        """No picture of these exists: turretless tank, pusher propeller, the 1961 types of the big powers. A neutral name stands there."""
        for owner, kinds in {"SWE": ("mt_diy_1961", "mt_diy_1964", "fb_diy_1940", "cas_diy_1945"), "USA": ("hftr_diy_1961", "tac_diy_1961"),
                             "CHI": ("hftr_diy_1961",), "ENG": ("hftr_diy_1961", "cas_diy_1961", "cv_nav_diy_1950"),
                             "GER": ("nav_diy_1961",), "ITA": ("nav_diy_1961",), "FRA": ("nav_diy_1961",)}.items():
            for kind in kinds:
                year = kind[-4:]
                self.assertIn(f" {year}型", texts("simp_chinese")[f"{owner}_dhge_{kind}"])
                self.assertIn(f" M{year[2:]} ", texts("english")[f"{owner}_dhge_{kind}"])

    def test_the_search_finds_the_fault_of_the_first_heavy_tank(self):
        """Two technologies unlock it, so without a picture of its own the game found none and showed a gun or a crate."""
        self.assertEqual(len(unlocked_by()["dhge_ht_diy_1917"]), 2)
        without = {name: file for name, file in sprites().items() if "dhge_ht_diy_1917" not in name}
        with mock.patch(f"{__name__}.sprites", lambda: without):
            self.assertIsNone(picture("dhge_ht_diy_1917", "JAP"))
        self.assertIsNotNone(picture("dhge_ht_diy_1917", "JAP"))

    def test_no_sprite_is_defined_twice_in_the_picture_file(self):
        names = [strip_quotes(value(n, "name")) for n in walk_nodes(parse_file(MOD / "interface/DHGE_v662_equipment_pictures.gfx")) if n.key == "SpriteType"]
        self.assertGreater(len(names), 1000)
        self.assertEqual(len(names), len(set(names)))

    def test_no_hook_creates_a_design_the_game_already_has(self):
        for path in sorted((MOD / "common/on_actions").glob("*.txt")):
            for node in walk_nodes(parse_file(path)):
                if node.key == "create_equipment_variant":
                    self.assertNotIn(strip_quotes(value(node, "type")), self.types, f"{path.name}:{node.line}")

    def test_the_first_version_has_no_number(self):
        for language in LANGUAGES:
            strong = texts(language, replace_only=True)
            for kind in ("TANK", "PLANE", "SHIP"):
                self.assertEqual(strong.get(f"EQUIPMENT_VERSION_0_{kind}"), "", (language, kind))

    def test_chassis_labels_fit_the_column(self):
        """Four digits and seven characters fit; one more wraps over the picture."""
        for kind in self.types:
            label = texts("simp_chinese")[kind]
            self.assertRegex(label, r"^\d{4}\D{1,7}$", kind)


# ---------------------------------------------------------------- focus trees
def place(tree: dict, offsets: dict[str, list]) -> dict[str, tuple[int, int]]:
    """Position of every focus with the offsets that the tree itself decides."""
    fs, done = tree["fs"], {}

    def at(name: str) -> tuple[int, int]:
        if name not in done:
            done[name] = (0, 0)
            f = fs[name]
            x, y = at(f["rp"]) if f["rp"] in fs else (0, 0)
            for dx, dy, trees in offsets.get(name, ()):
                if tree["id"] in trees:
                    x, y = x + dx, y + dy
            done[name] = (x + f["x"], y + f["y"])
        return done[name]

    return {name: at(name) for name in fs}


def focus_offsets(folder: Path) -> dict[str, list]:
    """Focus -> (dx, dy, trees for which it holds); offsets that wait for a flag belong to a later state and do not count."""
    result = defaultdict(list)
    for path in sorted(folder.glob("*.txt")):
        for node in walk_nodes(parse_file(path)):
            if node.key in ("focus", "shared_focus", "joint_focus") and isinstance(node.value, list):
                for offset in get_nodes(node.value, "offset"):
                    trigger = [c for t in get_nodes(children_of(offset), "trigger") for c in children_of(t)]
                    trees = {c.value for n in trigger for c in ([n] if n.key != "OR" else children_of(n)) if c.key == "has_focus_tree"}
                    if len(trigger) == 1 and trees:
                        result[value(node, "id")].append((*(int(float(value(offset, k) or 0)) for k in "xy"), trees))
    return result


def misleading(tree: dict, pos: dict[str, tuple[int, int]]) -> list[str]:
    """Focuses that seem to follow another one. The game draws a line below the prerequisite's row and then straight down."""
    cells = defaultdict(list)
    for name, cell in pos.items():
        cells[cell].append(name)
    found = []
    for name, f in tree["fs"].items():
        parents = [p for group in f["prereq"] for p in group if p in pos]
        x, y = pos[name]

        def others(row):
            return [o for o in cells[(x, row)] if o not in parents and cm._v660_co_visible(tree, name, o)]

        for parent in parents:
            if pos[parent][1] >= y:
                found.append(f"{tree['id']}: {name} stands beside or above its prerequisite {parent}")
            hidden = [o for row in range(pos[parent][1] + 1, y) for o in others(row) if cm._v660_co_visible(tree, parent, o)]
            if hidden:
                found.append(f"{tree['id']}: the line from {parent} to {name} runs behind {', '.join(hidden)}")
        if parents and others(y - 1) and all(y - pos[p][1] > 1 for p in parents):
            found.append(f"{tree['id']}: {name} stands under {others(y - 1)[0]}, but follows {', '.join(parents)}")
    return found


class FocusLines(unittest.TestCase):
    def test_no_focus_seems_to_follow_another(self):
        trees = cm._v660_focus_trees(MOD)
        self.assertGreater(len(trees), 150)
        offsets = focus_offsets(MOD / "common/national_focus")
        self.assertEqual([line for tree in trees for line in misleading(tree, place(tree, offsets))], [])

    def test_the_check_finds_the_faults(self):
        def tree(**focuses):
            fs = {name: {"x": x, "y": y, "rp": None, "prereq": [parents] if parents else []} for name, (x, y, *parents) in focuses.items()}
            t = {"id": "T", "fs": fs, "scope": {}}
            return misleading(t, place(t, {}))
        self.assertEqual(tree(A=(1, 1), B=(1, 2, "A"), C=(3, 2, "A")), [])
        self.assertRegex(tree(A=(1, 1), X=(3, 2), C=(3, 3, "A"))[0], "runs behind X")
        self.assertRegex(tree(A=(1, 1), X=(3, 2), C=(3, 3, "A"))[1], "stands under X")
        self.assertRegex(tree(A=(1, 2), C=(3, 2, "A"))[0], "beside or above")


# ---------------------------------------------------------------- country names
class CountryNames(unittest.TestCase):
    def cosmetic_tags(self):
        for path in sorted((MOD / "history/countries").glob("*.txt")):
            for node in walk_nodes(parse_file(path)):
                if node.key == "set_cosmetic_tag" and isinstance(node.value, str):
                    yield strip_quotes(node.value), path.name[:3]

    def test_every_country_name_of_a_start_exists(self):
        """The game tries the cosmetic tag, then the country's own tag, each with and without the ideology, and shows an
        empty line when it finds none. Names in replace/ cannot be covered by another file."""
        tags = set(self.cosmetic_tags())
        self.assertIn(("TNG_36TH_DIV", "TNG"), tags)
        self.assertGreater(len(tags), 25)
        for language in LANGUAGES:
            known = texts(language)
            for cosmetic, own in sorted(tags):
                for ideology in IDEOLOGIES:
                    for form in ("", "_DEF", "_ADJ"):
                        names = [f"{tag}{part}{form}" for tag in (cosmetic, own) for part in (f"_{ideology}", "")]
                        self.assertTrue(any(known.get(name) for name in names), (language, names))

    def test_a_renamed_country_keeps_its_name_with_the_article(self):
        """A tag with a name of its own but no _DEF would show the old name in sentences."""
        for language in LANGUAGES:
            known = texts(language)
            for cosmetic, _own in sorted(set(self.cosmetic_tags())):
                for name in [cosmetic, *(f"{cosmetic}_{ideology}" for ideology in IDEOLOGIES)]:
                    if known.get(name):
                        self.assertTrue(known.get(name + "_DEF") or known.get(cosmetic + "_DEF"), (language, name))

    def test_tunganistan(self):
        for language, wanted in zip(LANGUAGES, ("新三十六师", "New 36th Division")):
            strong = texts(language, replace_only=True)
            for name in ("TNG_36TH_DIV", *(f"TNG_36TH_DIV_{ideology}" for ideology in IDEOLOGIES)):
                self.assertEqual(strong.get(name), wanted, (language, name))

    def test_emptied_files_name_nothing(self):
        """These files keep vanilla's file of the same name out; their texts stand where no other file covers them."""
        for language in LANGUAGES:
            folder = MOD / "localisation" / language
            for family in ("state_names", "victory_points", "strategic_region_names", "countries", "parties", "equipment",
                           "loading_tips", "achievements", "difficulty", "ideas"):
                path = folder / f"{family}_l_{language}.yml"
                self.assertEqual(LOC_LINE.findall(path.read_text(encoding="utf-8-sig")), [], path.name)
            strong = texts(language, replace_only=True)
            for key in ("STATE_1385", "GER", "EQUIPMENT_VERSION"):
                self.assertTrue(strong.get(key), (language, key))

    def test_unit_levels_are_chinese(self):
        for kind in ("UNIT", "SHIP"):
            for level in range(5):
                self.assertRegex(texts("simp_chinese")[f"{kind}_LEVEL_{level}"], r"^[\u4e00-\u9fff]+( I{1,2})?$")


# ---------------------------------------------------------------- windows
def rectangle(node) -> tuple[int, int, int, int]:
    fields = {c.key.lower(): c for c in node.value if c.key}
    numbers = {}
    for block, names in (("position", ("x", "y")), ("size", ("width", "height"))):
        inner = {c.key.lower(): c.value for c in children_of(fields[block])} if block in fields else {}
        for name in names:
            numbers[name] = int(inner[name]) if re.fullmatch(r"-?\d+", inner.get(name, "")) else 0
    return numbers["x"], numbers["y"], numbers["width"], numbers["height"]


class ConstructionWindow(unittest.TestCase):
    # Seen in the pictures: the repair-factory count with its buttons, the close button and the title, in the 550 px wide window.
    TAKEN = {"count_container": (235, 5, 228, 34), "close_button": (506, 5, 36, 34), "construction_title": (45, 6, 185, 30)}
    TAB = 550

    def attached(self):
        """Windows that the scripted interface hangs into the construction tab."""
        names = {strip_quotes(value(gui, "window_name")) for path in (MOD / "common/scripted_guis").glob("*.txt")
                 for block in parse_file(path) if block.key == "scripted_gui" for gui in children_of(block)
                 if value(gui, "parent_window_token") == "construction_tab"}
        for path in sorted((MOD / "interface").glob("*.gui")):
            for block in parse_file(path):
                for node in children_of(block):
                    if isinstance(node.value, list) and strip_quotes(value(node, "name") or "") in names:
                        yield strip_quotes(value(node, "name")), rectangle(node)

    @staticmethod
    def overlap(a, b) -> bool:
        return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]

    def test_the_count_still_stands_where_the_check_expects_it(self):
        window = parse_file(MOD / "interface/countryconstructionsview.gui")
        box, = [n for n in walk_nodes(window) if isinstance(n.value, list) and value(n, "name") == "count_container"]
        self.assertEqual(rectangle(box)[:2], (-315, 12))
        self.assertEqual(self.TAB - 315, self.TAKEN["count_container"][0])

    def test_nothing_lies_over_the_controls_of_the_title_bar(self):
        windows = dict(self.attached())
        self.assertIn("DHGE_construction_speed_panel_window", windows)
        for name, box in windows.items():
            for control, taken in self.TAKEN.items():
                self.assertFalse(self.overlap(box, taken), f"{name} covers {control}")

    def test_the_check_finds_the_old_button(self):
        self.assertTrue(self.overlap((302, 7, 140, 29), self.TAKEN["count_container"]))


class DivisionRow(unittest.TestCase):
    PICTURE = MOD / "gfx/interface/unitcontrol/unit_entry_bg.dds"

    @staticmethod
    def rim(image) -> set[int]:
        """Columns inside the selected row that shine from top to bottom: a line across the division's name."""
        width, height = image.size[0] // 2, image.size[1]
        pixels = image.convert("RGBA").load()

        def bright(x):
            return sum(max(pixels[width + x, y][:3]) > 90 for y in range(4, height - 4))
        return {x for x in range(12, width - 12) if bright(x) > (height - 8) * 0.7}

    def test_no_line_crosses_the_selected_row(self):
        from PIL import Image, ImageDraw
        image = Image.open(self.PICTURE)
        self.assertEqual(image.size, (1056, 33))
        self.assertEqual(self.rim(image), set())
        marked = image.convert("RGBA")
        ImageDraw.Draw(marked).line((528 + 183, 0, 528 + 183, 32), fill=(196, 160, 88, 255))
        self.assertEqual(self.rim(marked), {183})


# ---------------------------------------------------------------- order of battle
class OrdersOfBattle(unittest.TestCase):
    NAMED = re.compile(r'\b(?:oob|(?:set|load)(?:_naval|_air)?_oob)\s*=\s*"?([^\s"{}]+)')

    def test_every_order_of_battle_exists(self):
        """history/units of the game is not loaded, so a name that only the game knows leads nowhere (Pakistan's PAK_1936)."""
        known = {path.stem.lower() for path in (MOD / "history" / "units").rglob("*.txt")}
        lost, seen = [], 0
        for folder in ("history/countries", "common", "events"):
            for path in sorted((MOD / folder).rglob("*.txt")):
                text = re.sub(r"#[^\n]*", "", path.read_text(encoding="utf-8-sig", errors="replace"))
                for name in self.NAMED.findall(text):
                    seen += 1
                    if name.lower() not in known:
                        lost.append((path.name, name))
        self.assertGreater(seen, 300)
        self.assertEqual(lost, [])


# ---------------------------------------------------------------- technology tree
class TechnologyTree(unittest.TestCase):
    """Seen in the game on 26 December 2026: pictures hung out of their tiles and names took three lines."""

    SPRITE = re.compile(r'name\s*=\s*"GFX_([\w.\-]+)_medium"\s*texture[fF]ile\s*=\s*"([^"]+)"')
    WIDE = 110

    def test_every_picture_fits_its_tile(self):
        """A technology with equipment has a wide tile unless it asks for the small one; every other one has a small tile."""
        from PIL import Image
        pictures = defaultdict(dict)
        for path in sorted((MOD / "interface").rglob("*.gfx")):
            for name, file in self.SPRITE.findall(path.read_text(encoding="utf-8-sig")):
                pictures[re.sub(r"^[A-Z]{3}_", "", name)][name] = file
                pictures[name][name] = file
        wrong, seen = [], 0
        for path in sorted((MOD / "common" / "technologies").glob("*.txt")):
            for tree in get_nodes(parse_file(path), "technologies"):
                for tech in children_of(tree):
                    body = children_of(tech)
                    if not get_nodes(body, "folder"):
                        continue
                    wide = bool(get_nodes(body, "enable_equipments")) and value(tech, "force_use_small_tech_layout") != "yes"
                    for name, file in pictures[tech.key].items():
                        if (MOD / file).is_file():
                            seen += 1
                            with Image.open(MOD / file) as image:
                                width = image.width
                            if width != 64 and (width > self.WIDE) != wide:
                                wrong.append((name, width))
        self.assertGreater(seen, 400)
        self.assertEqual(wrong, [])

    def test_every_equipment_picture_fills_its_slot(self):
        """Seen in the production list: missiles showed the square picture of a technology, with bare green beside it."""
        from PIL import Image
        types = set()
        for path in (MOD / "common" / "units" / "equipment").glob("*.txt"):
            for block in get_nodes(parse_file(path), "equipments"):
                types |= {node.key for node in children_of(block)}
        narrow, missing, seen = [], [], 0
        for path in sorted((MOD / "interface").rglob("*.gfx")):
            for name, file in self.SPRITE.findall(path.read_text(encoding="utf-8-sig")):
                if name not in types and re.sub(r"^[A-Z]{3}_", "", name) not in types:
                    continue
                if not (MOD / file).is_file():
                    missing.append((name, file))
                    continue
                seen += 1
                with Image.open(MOD / file) as image:
                    if image.width <= self.WIDE:
                        narrow.append((name, image.size))
        self.assertGreater(seen, 1000)
        self.assertEqual((narrow, missing), ([], []))

    def test_pictures_are_spelled_like_their_technology(self):
        """The 1955 carrier fighter had its national pictures under "cv_Fighter_1955": every country could get the MiG-19K."""
        techs = {}
        for path in (MOD / "common" / "technologies").glob("*.txt"):
            for tree in get_nodes(parse_file(path), "technologies"):
                techs |= {tech.key.lower(): tech.key for tech in children_of(tree) if tech.key}
        types = {node.key for path in (MOD / "common" / "units" / "equipment").glob("*.txt")
                 for block in get_nodes(parse_file(path), "equipments") for node in children_of(block)}
        wrong = []
        for path in sorted((MOD / "interface").rglob("*.gfx")):
            if path == MOD / "interface" / "Technologies.gfx":  # old pictures that replace/ covers
                continue
            for name, _file in self.SPRITE.findall(path.read_text(encoding="utf-8-sig")):
                for part in (name, re.sub(r"^[A-Z]{3}_", "", name)):
                    if part not in types and techs.get(part.lower(), part) != part:
                        wrong.append((path.name, name))
        self.assertGreater(len(techs), 400)
        self.assertEqual(wrong, [])

    def test_small_tiles_look_alike_on_every_tab(self):
        """The capital ship tab had small tiles without a frame, and both naval tabs had them 14 pixels to the right."""
        gfx = (MOD / "interface" / "countrytechtreeview.gfx").read_text(encoding="utf-8-sig")
        frames = re.findall(r'"GFX_technology_\w+_folder_small_(available|unavailable|researched)_item_bg"\s*texture[fF]ile\s*=\s*"([^"]+)"', gfx)
        self.assertGreater(len(frames), 30)
        self.assertEqual({file.rsplit("//", 1)[-1] for _, file in frames},
                         {f"tech_big_doctrine_{state}_item_bg.dds" for state in ("available", "unavailable", "researched")})
        gui = (MOD / "interface" / "countrytechtreeview.gui").read_text(encoding="utf-8-sig")
        for tab in ("naval_screens", "naval_capital", "infantry", "artillery"):
            tile = gui.split(f'name = "techtree_{tab}_folder_small_item"', 1)[1].split('name = "bonus_icon"', 1)[0]
            self.assertEqual(re.findall(r"position = \{ x ?= ?(-?\d+) y ?= ?(-?\d+) \}", tile)[1:], [("-20", "-20"), ("-12", "-12")], tab)

    def test_chinese_focus_names_keep_to_two_lines(self):
        """A line holds about ten Chinese characters and breaks at a space, so "1935 ..." wastes a line."""
        def width(text):
            return sum(1 if ord(c) > 0x2E7F else .35 if c in " .,'·:;!|" else .6 for c in text)

        def lines(text, full=10.35):
            count, used = 1, 0.0
            for part in text.split(" "):
                gap = .35 if used else 0
                if used + gap + width(part) <= full:
                    used += gap + width(part)
                    continue
                if used:
                    count, used = count + 1, 0.0
                for char in part:
                    if used + width(char) > full:
                        count, used = count + 1, 0.0
                    used += width(char)
            return count

        self.assertEqual(lines("1935 李滋罗斯访华护航法币改革"), 3)
        self.assertEqual(lines("1935年李滋罗斯访华护航法币改革"), 2)
        shown = texts("simp_chinese")
        long = {}
        for path in sorted((MOD / "common" / "national_focus").glob("*.txt")):
            for key in re.findall(r"^\s*id\s*=\s*([\w.\-]+)", path.read_text(encoding="utf-8-sig"), re.M):
                name = shown.get(key, "")
                if "[" not in name and "$" not in name and lines(name) > 2:
                    long[key] = name
        self.assertEqual(long, {})


class NewsWindow(unittest.TestCase):
    """Seen in the game on 26 December 2026: the text of a news event covered its picture."""

    def test_news_texts_start_with_the_newspaper_header(self):
        """The header is a run of empty lines that moves the text below the picture."""
        files = ("DHGE_s38_history_windows.txt", "DHGE_v630_games_events.txt")
        keys = set()
        for name in files:
            for event in get_nodes(parse_file(MOD / "events" / name), "news_event"):
                for desc in get_nodes(children_of(event), "desc"):
                    keys.add(value(desc, "text") if children_of(desc) else desc.value)
        self.assertGreater(len(keys), 12)
        for language in ("english", "simp_chinese"):
            texts = {}
            for path in (MOD / "localisation" / language).glob("DHGE_*.yml"):
                texts.update(re.findall(r'(?m)^\s*([\w.]+):\d*\s*"(.*)"', path.read_text(encoding="utf-8-sig")))
            self.assertEqual([key for key in sorted(keys) if "GetNewsIcon]" not in texts.get(key, "")], [], language)


if __name__ == "__main__":
    unittest.main()
