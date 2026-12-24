"""1938 start: colonies and governments outside the deep countries (tools/start1938_world.py)."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as builder
import start1938_countries as countries
import start1938_world as world_data
import test_v650_start1938_countries as base
from _paths import skip_unless_assets
from pdx_parser import Node, children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes

MOD_DIR = Path(__file__).resolve().parent.parent / "mod"
EFFECTS = MOD_DIR / "common/scripted_effects/DHGE_s38_world_colony_effects.txt"
COLONIAL = MOD_DIR / "common/on_actions/DHGE_v220_colonial_on_actions.txt"
START = date(1938, 9, 28)
MAIN = "DHGE_s38_world_colony_start_effect"

GROUPS = {
    "authoritarian": "colonial_administration monarchism military_dictatorship authoritarian_conservatism",
    "democratic": "social_democracy social_conservatism social_liberalism league_of_nations_administration",
    "socialist": "socialism",
    "fascist": "fascism",
}
PARTY = {ideology: party for party, names in GROUPS.items() for ideology in names.split()}

# Everyone this module or its effect puts in office: first and last day, or month or year where no source at hand gives the
# day. The last day is that of death where it ended the term.
TERMS = {
    "AFG_Mohammad_Zahir_Shah": ((1933, 11), (1973, 7)),
    "AOI_Amedeo_di_Savoia": ((1937, 12, 21), (1941, 5, 19)),
    "DHGE_ADN_Bernard_Reilly": ((1931,), (1940,)),
    "DHGE_AOF_Jules_Brevie": ((1937, 1, 14), (1939, 8, 20)),
    "DHGE_ARG_Ramon_Castillo": ((1938, 2, 20), (1942, 6)),
    "DHGE_ARG_Roberto_Maria_Ortiz": ((1938, 2, 20), (1942, 6)),
    "BOL_German_Busch": ((1937, 7, 13), (1939, 8, 23)),
    "DHGE_BWA_Shenton_Thomas": ((1934, 11, 9), (1942, 2)),
    "DHGE_KOR_Minami_Jiro": ((1936, 8), (1942, 5)),
    "DHGE_PGR_Trenchard_Fowle": ((1932, 9), (1939, 9)),
    "DHGE_RUN_Eugene_Jungers": ((1932, 8, 18), (1946, 7, 5)),
    "DHGE_s38_CUB_Federico_Laredo_Bru": ((1936, 12, 24), (1940, 10)),
    "DHGE_s38_ECU_Manuel_Maria_Borrero": ((1938, 8, 10), (1938, 12, 2)),
    "DHGE_s38_NFL_Humphrey_Walwyn": ((1936,), (1946,)),
    "DHGE_s38_NIC_Anastasio_Somoza_Garcia": ((1937, 1, 1), (1947,)),
    "DHGE_s38_PAR_Felix_Paiva": ((1937, 8), (1939, 8)),
    "DHGE_v260_BNB_Charles_Robert_Smith": ((1937,), (1946,)),
    "DHGE_v260_KWT_Kuniaki_Koiso_Kwt": ((1936, 3, 6), (1939, 9, 7)),
    "DHGE_v260_NYO_Kenjiro_Kitajima": ((1936, 9, 19), (1940, 4, 9)),
    "DHGE_v280_VEN_Eleazar_Lopez_Contreras": ((1935, 12), (1941, 5)),
    "DHGE_v302_AOF_Marcel_de_Coppet": ((1936,), (1938, 7, 14)),
    "DHGE_v302_NGA_Bernard_Bourdillon": ((1935, 11, 1), (1943,)),
    "DHGE_v302_PAL_Harold_MacMichael": ((1938, 3, 3), (1944, 8, 30)),
    "DHGE_v302_SUD_Stewart_Symes": ((1934, 1, 10), (1940, 10, 19)),
    # Sources disagree on the end: November 1938 or January 1939.
    "DHGE_v420_LEB_Damien_de_Martel": ((1933, 7, 16), (1938, 11)),
    "DEI_AT_van_Starkenborgh_Stachouwer": ((1936, 9), (1942, 3)),
    "EGY_Farouk_I": ((1936, 4, 28), (1952, 7)),
    "ENG_Archibald_Cochrane": ((1936,), (1941,)),
    "HAT_Tayfur_Sokmen": ((1938, 9, 2), (1939, 7)),
    "IRQ_Ghazi_I": ((1933, 9, 8), (1939, 4, 4)),
    "ITA_Italo_Balbo": ((1934, 1), (1940, 6, 28)),
    "PHI_Manuel_L_Quezon": ((1935, 11, 15), (1944, 8, 1)),
    "PHI_Sergio_Osmena": ((1935, 11, 15), (1944, 8, 1)),
    "SIA_Ananda_Mahidol": ((1935, 3, 2), (1946, 6, 9)),
    "SIA_Phraya_Phahonphonphayuhasena": ((1933, 6), (1938, 12, 16)),
    "TAN_Polat_Oyun": ((1938, 3, 2), (1940, 4, 4)),
}
# Left two months before the start; his acting successor is not in the mod.
OUT_OF_OFFICE = {"DHGE_v302_AOF_Marcel_de_Coppet"}
# Dead or out of office on 28 September 1938, and in office in the history of 1933.
GONE = """AFG_Mohammad_Nadir_Khan ARG_Agustin_Pedro_Justo BOL_Daniel_Salamanca CUB_Gerardo_Machado
    DEI_Bonifacius_Cornelis_de_Jonge ECU_Juan_de_Dios_Martinez EGY_Fuad_I IRQ_Faisal_I MAL_Andrew_Caldecott
    MON_Peljidiin_Genden NIC_Juan_Bautista_Sacasa PAR_Eusebio_Ayala SIA_Prajadhipok TIB_Thubten_Gyatso
    VEN_Juan_Vicente_Gomez VIN_Pierre_Pasquier NFL_David_Murray_Anderson PHI_Theodore_Roosevelt_Jr""".split()


@lru_cache(maxsize=None)
def mine() -> dict[str, str]:
    return {tag: "\n".join(lines) + "\n" for tag, lines in world_data.bodies().items()}


@lru_cache(maxsize=None)
def earlier() -> dict[str, str]:
    """The blocks without this module's lines, whether or not the builder has merged them yet."""
    return {tag: text.replace(mine().get(tag, "\0"), "", 1) for tag, text in countries.country_bodies().items()}


@lru_cache(maxsize=None)
def nodes(tag: str) -> list[Node]:
    """The 1938 history of a country: what 1933 leaves, the older lines of the block, then these."""
    return [*base.history(tag), *parse_text(earlier().get(tag, "")), *parse_text(mine()[tag])]


def effect_text() -> str:
    return EFFECTS.read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def effects() -> dict[str, list[Node]]:
    return {node.key: children_of(node) for node in parse_file(EFFECTS)}


def scoped(parts: list[Node], scope: str = "ENG", limits: tuple[Node, ...] = ()):
    """(scope, conditions, effect) of everything the start effect does, in order."""
    for node in parts:
        inner = children_of(node) if isinstance(node.value, list) else []
        if node.key == "if":
            own = tuple(n for block in get_nodes(inner, "limit") for n in children_of(block))
            yield from scoped([n for n in inner if n.key != "limit"], scope, limits + own)
        elif node.key in effects():
            yield from scoped(effects()[node.key], scope, limits)
        elif re.fullmatch(r"[A-Z]{3}", node.key or ""):
            yield from scoped(inner, node.key, limits)
        else:
            yield scope, limits, node


@lru_cache(maxsize=None)
def steps() -> tuple:
    return tuple(scoped(effects()[MAIN]))


def appointed(nodes_: list[Node]) -> list[tuple[str, str]]:
    """(person, ideology) of the leaders these effects install."""
    out = []
    for node in nodes_:
        if node.key not in ("add_country_leader_role", "promote_character", "create_country_leader"):
            continue
        parts = children_of(node)
        role = children_of(get_nodes(parts, "country_leader")[0]) if node.key == "add_country_leader_role" else parts
        out.append((first_scalar(parts, "character") or first_scalar(parts, "name"), first_scalar(role, "ideology")))
    return out


def in_office(person: str, terms=TERMS) -> bool:
    """A month or a year without a day only counts when it lies wholly on the right side of the start."""
    first, last = terms[person]
    return date(*(*first, 12, 30)[:3] if len(first) == 1 else (*first, 30)[:3]) <= START < date(*(*last, 1, 1)[:3])


def sprites() -> set[str]:
    found = set()
    for path in base.merged("interface", "*.gfx"):
        found.update(re.findall(r'"(GFX_\w+)"', path.read_text(encoding="utf-8-sig", errors="replace")))
    return found


def text_exists(key: str, language: str) -> bool:
    return key in world_data.TEXTS or key in base.localised(language)


@skip_unless_assets(standalone=True)
class BodiesTest(unittest.TestCase):
    def test_builder_accepts_every_body(self):
        for tag, text in mine().items():
            self.assertEqual(list(builder.body_problems(base.world(), tag, text)), [], tag)

    def test_nothing_is_set_twice(self):
        """The builder appends these lines to the older block, and what is written last would silently win."""
        single = ("set_politics", "set_popularities", "set_cosmetic_tag", "set_stability", "set_war_support")
        for tag in set(mine()) & set(earlier()):
            old, new = parse_text(earlier()[tag]), parse_text(mine()[tag])
            for key in single:
                self.assertFalse(get_nodes(old, key) and get_nodes(new, key), f"{tag} {key}")
            for key, field in (("set_party_name", "ideology"), ("set_variable", "var")):
                names = [first_scalar(children_of(n), field) for n in [*get_nodes(old, key), *get_nodes(new, key)]]
                self.assertEqual(len(names), len(set(names)), f"{tag} {key}")
            for key in ("set_country_flag", "add_ideas", "end_puppet", "give_guarantee", "retire_character"):
                self.assertFalse(set(base.listed(old, key)) & set(base.listed(new, key)), f"{tag} {key}")

    def test_popularities_add_up_and_the_ruling_party_has_support(self):
        for tag in mine():
            party = first_scalar(children_of(get_nodes(nodes(tag), "set_politics")[-1]), "ruling_party")
            shares = {n.key: float(n.value) for n in children_of(get_nodes(nodes(tag), "set_popularities")[-1])}
            self.assertEqual(sum(shares.values()), 100, tag)
            self.assertGreater(shares.get(party, 0), 0, tag)

    def test_leader_belongs_to_the_ruling_party(self):
        for tag in mine():
            party = first_scalar(children_of(get_nodes(nodes(tag), "set_politics")[-1]), "ruling_party")
            for person, ideology in appointed(parse_text(mine()[tag])):
                self.assertEqual(PARTY[ideology], party, f"{tag} {person}")

    def test_no_election_is_overdue(self):
        for tag in mine():
            parts = children_of(get_nodes(nodes(tag), "set_politics")[-1])
            last = first_scalar(parts, "last_election")
            if first_scalar(parts, "elections_allowed") == "yes" and last:
                year, month, _ = map(int, last.strip('"').split("."))
                self.assertGreater(year * 12 + month + int(first_scalar(parts, "election_frequency")), 1938 * 12 + 9, tag)

    def test_ministers_exist_and_leave_before_others_arrive(self):
        for tag, text in mine().items():
            body, recruited = parse_text(text), set(base.scalars(nodes(tag), "recruit_character"))
            before = base.listed([*base.history(tag), *parse_text(earlier().get(tag, ""))], "add_ideas")
            for idea in base.listed(body, "remove_ideas"):
                self.assertIn(idea, before, tag)
            for idea in base.listed(body, "add_ideas"):
                if idea in base.advisors():
                    self.assertIn(base.advisors()[idea][0], recruited, tag)
                else:
                    self.assertIn(idea, base.idea_categories(), tag)
            keys = [node.key for node in body if node.key in ("remove_ideas", "add_ideas")]
            self.assertEqual(keys, sorted(keys, reverse=True), tag)

    def test_one_minister_per_post(self):
        for tag, text in mine().items():
            old = [*base.history(tag), *parse_text(earlier().get(tag, ""))]
            held = set(base.listed(old, "add_ideas")) - set(base.listed([*old, *parse_text(text)], "remove_ideas"))
            held |= set(base.listed(parse_text(text), "add_ideas"))
            posts = [base.advisors()[i][1] for i in held if i in base.advisors()]
            new = [base.advisors()[i][1] for i in base.listed(parse_text(text), "add_ideas") if i in base.advisors()]
            for post in new:
                self.assertEqual(posts.count(post), 1, f"{tag} {post}")

    def test_people_are_recruited_and_retired_ones_hold_nothing(self):
        for tag, text in mine().items():
            body, recruited = parse_text(text), base.scalars(nodes(tag), "recruit_character")
            self.assertEqual(len(recruited), len(set(recruited)), tag)
            for name in base.scalars(body, "recruit_character"):
                self.assertIn(name, base.characters())
            leaders = {name for name, _ in appointed(body)}
            out = set(base.listed(nodes(tag), "remove_ideas"))
            held = {base.advisors()[i][0] for i in base.listed(nodes(tag), "add_ideas") if i in base.advisors() and i not in out}
            for name in base.scalars(body, "retire_character"):
                self.assertIn(name, recruited, tag)
                self.assertNotIn(name, leaders | held, tag)
            self.assertFalse(leaders & held, tag)

    def test_removed_posts_exist(self):
        found = 0
        sources = [(tag, node) for tag, text in mine().items() for node in parse_text(text)]
        for tag, node in [*sources, *((scope, node) for scope, _, node in steps())]:
            if node.key == "remove_advisor_role":
                parts = children_of(node)
                slots = [first_scalar(children_of(a), "slot")
                         for a in get_nodes(base.characters()[first_scalar(parts, "character")], "advisor")]
                self.assertIn(first_scalar(parts, "slot"), slots, tag)
                found += 1
        self.assertEqual(found, 5)

    def test_technologies_are_italys_and_new_to_italian_africa(self):
        def known(tag):
            return {n.key for block in get_nodes(base.history(tag), "set_technology") for n in children_of(block)}
        new = {n.key for block in get_nodes(parse_text(mine()["AOI"]), "set_technology") for n in children_of(block)}
        self.assertEqual(new, set(world_data.AOI_TECHS))
        self.assertFalse(new - set(base.techs()))
        self.assertFalse(new - known("ITA"))
        self.assertFalse(new & known("AOI"))

    def test_subjects_are_unknown_to_1933_and_made_by_the_effect(self):
        made = {(scope, first_scalar(children_of(node), "target")) for scope, _, node in steps() if node.key == "set_autonomy"}
        for overlord, tags in world_data.SUBJECTS_1938.items():
            for tag in tags:
                self.assertIn(tag, base.world().country_files)
                self.assertIn((overlord, tag), made)


@skip_unless_assets(standalone=True)
class EffectTest(unittest.TestCase):
    def test_every_country_is_asked_for_before_it_is_touched(self):
        for scope, limits, node in steps():
            if scope == "ENG" and node.key == "log":
                continue
            asked = {n.key for n in limits if isinstance(n.value, list) and first_scalar(children_of(n), "exists") == "yes"}
            wanted = {first_scalar(children_of(node), "target")} if node.key == "set_autonomy" else {scope}
            if scope == "ENG" and node.key == "random_character":
                wanted = {"BRM"}
            self.assertLessEqual(wanted, asked, f"{scope} {node.key}")

    def test_government_follows_the_change_of_autonomy(self):
        seen = {}
        for scope, _, node in steps():
            if node.key == "set_autonomy":
                target = first_scalar(children_of(node), "target")
                self.assertNotIn(target, seen, "politics are lost to a later set_autonomy")
                seen[target] = []
            elif scope in seen:
                seen[scope].append(node.key)
        self.assertEqual(set(seen), {"AOI", "BRM", "HAT", "EGY", "NFL", "PHI"})
        for tag, keys in seen.items():
            self.assertIn("set_politics", keys, tag)
            self.assertIn("set_popularities", keys, tag)
            self.assertTrue({"add_country_leader_role", "promote_character", "create_country_leader"} & set(keys), tag)

    def test_popularities_and_ruling_party(self):
        party = {}
        for scope, _, node in steps():
            parts = children_of(node) if isinstance(node.value, list) else []
            if node.key == "set_politics":
                party[scope] = first_scalar(parts, "ruling_party")
            elif node.key == "set_popularities":
                shares = {n.key: float(n.value) for n in parts}
                self.assertEqual(sum(shares.values()), 100, scope)
                self.assertEqual(max(shares, key=shares.get), party[scope], scope)
            for person, ideology in appointed([node]):
                if scope in party:
                    self.assertEqual(PARTY[ideology], party[scope], person)

    def test_autonomy_states_exist(self):
        known = {first_scalar(children_of(n), "id") for path in base.merged("common/autonomous_states")
                 for n in parse_file(path) if n.key == "autonomy_state"}
        for _, _, node in steps():
            if node.key == "set_autonomy":
                self.assertIn(first_scalar(children_of(node), "autonomy_state"), known)

    def test_states_provinces_and_names_exist(self):
        for _, _, node in steps():
            parts = children_of(node) if isinstance(node.value, list) else []
            if node.key == "give_resource_rights":
                self.assertIn(int(first_scalar(parts, "state")), base.world().states)
            if node.key == "set_province_name":
                self.assertIn(int(first_scalar(parts, "id")), base.world().provinces)
                for language in ("simp_chinese", "english"):
                    self.assertTrue(text_exists(first_scalar(parts, "name"), language))
            if node.key == "add_dynamic_modifier":
                names = {n.key for path in base.merged("common/dynamic_modifiers") for n in parse_file(path)}
                self.assertIn(first_scalar(parts, "modifier"), names)

    def test_promoted_characters_have_the_role(self):
        for scope, _, node in steps():
            if node.key != "promote_character":
                continue
            name, ideology = appointed([node])[0]
            own = {first_scalar(children_of(r), "ideology") for r in get_nodes(base.characters()[name], "country_leader")}
            own |= {i for n, i in appointed(parse_text(mine().get(scope, ""))) if n == name}
            self.assertIn(ideology, own, name)

    def test_added_roles_are_new(self):
        for scope, _, node in steps():
            if node.key == "add_country_leader_role":
                name, ideology = appointed([node])[0]
                own = {first_scalar(children_of(r), "ideology") for r in get_nodes(base.characters()[name], "country_leader")}
                self.assertNotIn(ideology, own, name)
                home = "ENG" if scope == "BRM" else scope
                self.assertIn(name, base.scalars(base.history(home), "recruit_character"))

    def test_helpers_are_called_and_braces_balance(self):
        text = effect_text()
        self.assertEqual(text.count("{"), text.count("}"))
        for name in set(effects()) - {MAIN}:
            self.assertRegex(text, rf"(?m)^\t+{name} = yes$")


@skip_unless_assets(standalone=True)
class PeopleTest(unittest.TestCase):
    def everyone(self) -> set[str]:
        people = {name for text in mine().values() for name, _ in appointed(parse_text(text))}
        people |= {name for _, _, node in steps() for name, _ in appointed([node])}
        for text in mine().values():
            people |= {base.advisors()[i][0] for i in base.listed(parse_text(text), "add_ideas") if i in base.advisors()}
        return people

    def test_nobody_dead_or_out_of_office_governs(self):
        people = self.everyone()
        self.assertEqual(people, set(TERMS))
        self.assertEqual({person for person in people if not in_office(person)}, OUT_OF_OFFICE)

    def test_the_check_sees_the_dead_and_the_dismissed(self):
        terms = {"dead": ((1933,), (1938, 9, 27)), "month unclear": ((1938, 9), (1940,)), "year unclear": ((1933,), (1938,)),
                 "later": ((1938, 9, 29), (1940,)), "fine": ((1938, 9, 28), (1938, 9, 29)), "years": ((1937,), (1939,))}
        self.assertEqual([name for name in terms if in_office(name, terms)], ["fine", "years"])

    def test_people_of_1933_are_gone(self):
        retired = {name for text in mine().values() for name in base.scalars(parse_text(text), "retire_character")}
        self.assertFalse(set(GONE) - retired)

    def test_pictures_traits_and_names(self):
        known = sprites()
        for source in [*(parse_text(t) for t in mine().values()), [node for _, _, node in steps()]]:
            for node in source:
                if node.key not in ("create_country_leader", "add_country_leader_role", "promote_character"):
                    continue
                parts = children_of(node)
                role = children_of(get_nodes(parts, "country_leader")[0]) if node.key == "add_country_leader_role" else parts
                for block in get_nodes(role, "traits"):
                    for trait in children_of(block):
                        self.assertIn(trait.key or trait.value, base.traits())
                if desc := first_scalar(role, "desc"):
                    self.assertTrue(text_exists(desc, "simp_chinese"), desc)
                name = first_scalar(parts, "name") or first_scalar(parts, "character")
                for language in ("simp_chinese", "english"):
                    self.assertTrue(text_exists(name, language), f"{name} {language}")
                pictures = [first_scalar(parts, "picture")] if node.key == "create_country_leader" else [
                    first_scalar(children_of(c), "large") for p in get_nodes(base.characters()[name], "portraits")
                    for kind in ("civilian", "army", "navy") for c in get_nodes(children_of(p), kind)]
                self.assertTrue(set(pictures) & known, f"{name} {pictures}")


@skip_unless_assets(standalone=True)
class TextTest(unittest.TestCase):
    def test_names_of_parties_exist(self):
        for source in [*(parse_text(t) for t in mine().values()), [node for _, _, node in steps()]]:
            for node in get_nodes(source, "set_party_name"):
                for key in ("name", "long_name"):
                    for language in ("simp_chinese", "english"):
                        self.assertTrue(text_exists(first_scalar(children_of(node), key), language))

    def test_texts_are_used_and_in_both_languages(self):
        used = "\n".join(mine().values()) + effect_text()
        for key, (chinese, english) in world_data.TEXTS.items():
            self.assertRegex(used, rf"\b{key}\b")
            self.assertRegex(chinese, r"[\u4e00-\u9fff]")
            self.assertNotRegex(english, r"[\u4e00-\u9fff]")
            self.assertNotIn("\u3007", chinese)

    def test_cosmetic_names_exist(self):
        for source in [*(parse_text(t) for t in mine().values()), [node for _, _, node in steps()]]:
            for tag in base.scalars(source, "set_cosmetic_tag"):
                if tag == "TAN_1935":  # Only changes the flag; TAN_Flag.1 sets it in the 1933 start.
                    self.assertTrue(any(p.stem == "TAN_1935_communist" for p in base.merged("gfx/flags", "TAN*.tga")))
                    continue
                for language in ("simp_chinese", "english"):
                    keys = base.localised(language)
                    self.assertTrue(f"{tag}_AUTONOMY_Colony" in keys or any(f"{tag}_{party}" in keys for party in GROUPS), tag)

    def test_encoding(self):
        data = EFFECTS.read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", data)
        self.assertNotIn("\u3007", data.decode("utf-8"))


# The colonies of 1933 that belong to someone else in 1938: guard state, the tag's marker in the file, overlord.
GUARDED = {"ERI": (550, "ITA"), "SOM": (559, "ITA")}


def colony_section(text: str, tag: str, index: int) -> str:
    """The lines of one colony in the historical (0) or the standard map (1)."""
    starts = [m.start() for m in re.finditer(rf"(?m)^\t{{5}}# {tag} \(overlord: ", text)]
    end = re.compile(r"(?m)^\t{5}# \w{3} \(overlord: |^\t{0,4}\}").search(text, starts[index] + 10)
    return text[starts[index]:end.start()]


def run(nodes_: list[Node], owners: dict[int, str]) -> list[str]:
    """Flat list of what a colony section does, with ownership tests answered from the given map."""
    out = []
    for node in nodes_:
        parts = children_of(node) if isinstance(node.value, list) else []
        if node.key == "if" and (limit := get_nodes(parts, "limit")):
            asked = [(n.key, first_scalar(children_of(n), "is_owned_by")) for n in children_of(limit[0]) if (n.key or "").isdigit()]
            if asked:
                if all(owners.get(int(state)) == owner for state, owner in asked):
                    out += run([n for n in parts if n.key != "limit"], owners)
                continue
        out += [f"{node.key}(", *run(parts, owners), ")"] if parts else [f"{node.key} {node.op} {node.value}"]
    return out


def colony_problems(text: str) -> list[str]:
    """What is wrong with the 1938 guards, empty when the file is right."""
    problems = []
    for index in (0, 1):
        for tag, (state, owner) in GUARDED.items():
            parsed = parse_text(colony_section(text, tag, index))
            if run(parsed, {}):
                problems.append(f"{tag} {index}: runs although {state} is not {owner}'s")
            if f"transfer_state = {state}" not in run(parsed, {state: owner}):
                problems.append(f"{tag} {index}: does not run for {owner}")
        syria = parse_text(colony_section(text, "SYR", index))
        if "transfer_state = 803" in run(syria, {}):
            problems.append(f"SYR {index}: takes Hatay from whoever owns it")
        if "transfer_state = 803" not in run(syria, {803: "FRA"}) or "transfer_state = 680" not in run(syria, {}):
            problems.append(f"SYR {index}: loses its own states")
        if "is_owned_by" in colony_section(text, "RIF", index):
            problems.append(f"RIF {index}: is not to be blocked")
    return problems


class ColonyGuardTest(unittest.TestCase):
    def setUp(self):
        self.text = builder.to_lf(COLONIAL.read_bytes().decode("utf-8"))

    def test_guards_in_both_maps(self):
        for tag in ("ERI", "SOM", "SYR", "RIF"):
            self.assertEqual(len(re.findall(rf"(?m)^\t{{5}}# {tag} \(overlord: ", self.text)), 2, tag)
        self.assertEqual(colony_problems(self.text), [])

    def test_missing_guards_are_noticed(self):
        for tag, (state, owner) in GUARDED.items():
            broken = self.text.replace(f"{state} = {{ is_owned_by = {owner} }}", "always = yes", 1)
            self.assertNotEqual(broken, self.text)
            self.assertTrue(any(p.startswith(f"{tag} 0") for p in colony_problems(broken)), tag)
        broken = self.text.replace("if = { limit = { 803 = { is_owned_by = FRA } } transfer_state = 803 }", "transfer_state = 803", 1)
        self.assertTrue(any(p.startswith("SYR 0") for p in colony_problems(broken)))
        broken = self.text.replace("803 = { is_owned_by = FRA }", "803 = { is_owned_by = TUR }")
        self.assertEqual(len(colony_problems(broken)), 2)

    @skip_unless_assets(standalone=True)
    def test_other_starts_own_what_the_guards_ask_for(self):
        """The colonies are only split off in the 1933 and 1938 starts, so the 1933 owner decides."""
        states = base.world().states  # as in 1933; world().owners has those of 1938
        for tag, (state, owner) in GUARDED.items():
            self.assertEqual(states[state].owner, owner, tag)
        self.assertEqual(states[803].owner, "FRA")

    def test_both_maps_have_the_same_sections(self):
        for tag in GUARDED:
            self.assertEqual(colony_section(self.text, tag, 0), colony_section(self.text, tag, 1), tag)

    def test_line_endings_are_uniform(self):
        data = COLONIAL.read_bytes()
        self.assertIn(data.count(b"\r"), (0, data.count(b"\n")))


if __name__ == "__main__":
    unittest.main()
