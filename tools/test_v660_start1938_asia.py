"""East Asia on 28 September 1938: data of tools/start1938_asia.py and DHGE_s38_world_asia_effects.txt."""
from __future__ import annotations

import json
import re
import sys
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as builder
import build_start1938_startup as startup
import start1938_asia as asia
import test_v650_start1938_countries as old
from _paths import skip_unless_assets
from pdx_parser import Node, children_of, first_scalar, get_nodes, parse_file, parse_text, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
EFFECTS = MOD / "common/scripted_effects/DHGE_s38_world_asia_effects.txt"
CALLER = MOD / "common/on_actions/DHGE_zz_s38_world_on_actions.txt"
LEDGER = ROOT / "tools/data/start1938_ledger.json"
START_YEAR = 1938
SIDES = {"JAP": asia.JAPAN_SIDE, "CHI": asia.CHINA_SIDE}
# Stability and war support of the design book (2.3), with everything counted that the files show.
TARGETS = {"JAP": (0.55, 0.75), "CHI": (0.45, 0.80), "PRC": (0.75, 0.85)}
# Flags of events that come later, or that would close something the start needs open.
MUST_STAY_UNSET = set("""
DHGE_chi_moved_to_chongqing DHGE_v301_chi_capital_relocated DHGE_CHI_wang_hanoi_fired DHGE_CHI_wang_active
DHGE_mengjiang_united DHGE_v301_comm_wuhan DHGE_v301_comm_guangzhou DHGE_WJW_established DHGE_NCG_reorganized_ncpc
DHGE_shanghai_isolated_island_ended DHGE_n4a_wannan_done DHGE_v302_n4a_huangqiao_done SJW_Japanese_Victory
DHGE_se_fired_21 DHGE_CHI_hapro_active Pailingmiao_Defects DHGE_prc_long_march_active
""".split())


@lru_cache(maxsize=None)
def own(tag: str) -> list[Node]:
    return parse_text("\n".join(asia.bodies()[tag]))


@lru_cache(maxsize=None)
def before(tag: str) -> list[Node]:
    """What has run when the new lines of this country begin."""
    earlier = old.countries.country_bodies().get(tag, "")
    return [*old.history(tag), *parse_text(earlier.replace("\n".join(asia.bodies()[tag]), ""))]


def in_scope(tag: str) -> list[Node]:
    return [*before(tag), *own(tag)]


@lru_cache(maxsize=None)
def effects() -> dict[str, list[Node]]:
    return {node.key: children_of(node) for node in parse_file(EFFECTS)}


def effect_nodes() -> list[Node]:
    return [node for body in effects().values() for node in walk_nodes(body)]


@lru_cache(maxsize=None)
def mod_text() -> str:
    """Scripts that read flags and variables, without the files that only set them for this start."""
    skip = {"DHGE_s38_world_asia_effects.txt", "DHGE_s38_ledger_effects.txt", "DHGE_s38_startup_generated_effects.txt"}
    return "\n".join(path.read_text(encoding="utf-8-sig", errors="replace")
                     for folder in ("common", "events") for path in sorted((MOD / folder).rglob("*.txt"))
                     if path.name not in skip)


def is_read(flag: str) -> bool:
    return re.search(rf"has_(?:global|country)_flag = {re.escape(flag)}\b", mod_text()) is not None


# ------------------------------------------------------------------------------------- checks that must find mistakes
def office_problems(nodes: list[Node], recruits: set[str], held: list[str]) -> list[str]:
    """Ideas and ministers of one country: they exist, the person serves here, nobody arrives before the other left."""
    out, posts = [], old.advisors()
    added, removed = old.listed(nodes, "add_ideas"), old.listed(nodes, "remove_ideas")
    out += [f"{idea} is not there to be removed" for idea in removed if idea not in held]
    out += [f"{idea} is added twice" for idea, times in Counter([*held, *added]).items()
            if times > 1 and idea in added and idea not in removed]
    keys = [node.key for node in nodes if node.key in ("remove_ideas", "add_ideas")]
    if keys != sorted(keys, reverse=True):
        out.append("a minister arrives before the old one has left")
    for idea in added:
        if idea in posts:
            if posts[idea][0] not in recruits:
                out.append(f"{idea}: {posts[idea][0]} does not serve this country")
        elif idea not in old.idea_categories():
            out.append(f"{idea} does not exist")
    kept = [idea for idea in [*held, *added] if idea not in removed]
    seats = Counter(posts[idea][1] for idea in kept if idea in posts)
    out += [f"{seat} is filled {times} times" for seat, times in seats.items() if times > 1]
    return out


def tech_problems(names: list[str], known: set[str]) -> list[str]:
    out, tree = [], old.techs()
    have = known | set(names)
    for name, times in Counter(names).items():
        if times > 1 or name in known:
            out.append(f"{name} is given twice")
        if name not in tree:
            out.append(f"{name} does not exist")
            continue
        tech = tree[name]
        if tech.year > START_YEAR:
            out.append(f"{name} is of {tech.year}")
        if tech.before and not tech.before & have:
            out.append(f"{name} follows none of the known technologies")
        if tech.needs - have:
            out.append(f"{name} needs {sorted(tech.needs - have)}")
        if tech.excludes & have:
            out.append(f"{name} shuts {sorted(tech.excludes & have)}")
    return out


def order_problems(china: list[Node], japan: list[Node]) -> list[str]:
    """set_autonomy ends the wars of the new subject; the front has to stand before the war calls its members."""
    out = []

    def places(nodes: list[Node], key: str) -> list[int]:
        return [i for i, node in enumerate(nodes) if any(n.key == key for n in walk_nodes([node]))]

    if places(china, "declare_war_on") or places(china, "add_to_war"):
        out.append("CHI runs first and must not start the war")
    founded, joined = places(china, "create_faction_from_template"), places(china, "add_to_faction")
    if len(founded) != 1 or not joined or min(joined) < founded[0]:
        out.append("the front is founded once, and before anybody joins it")
    autonomy, declared, called = (places(japan, key) for key in ("set_autonomy", "declare_war_on", "add_to_war"))
    if not autonomy or not declared or max(autonomy) > min(declared):
        out.append("JAP gets a subject after the war was declared")
    if not called or max(declared, default=0) > min(called, default=-1):
        out.append("somebody is called to a war that is not declared")
    return out


def war_members(japan: list[Node]) -> dict[str, set[str]]:
    """Tag -> enemies it is led against by a line of the Japanese block."""
    out = {"JAP": {first_scalar(children_of(n), "target") for n in get_nodes(walk_nodes(japan), "declare_war_on")}}
    for scope in japan:
        for call in get_nodes(walk_nodes(children_of(scope)), "add_to_war"):
            out.setdefault(scope.key, set()).add(first_scalar(children_of(call), "enemy"))
    return out


def flag_problems(mine: dict[tuple[str, str], int], others: dict[tuple[str, str], str]) -> list[str]:
    out = [f"{scope} {flag} is set {times} times" for (scope, flag), times in mine.items() if times > 1]
    out += [f"{scope} {flag} is also set by {others[scope, flag]}" for scope, flag in mine if (scope, flag) in others]
    out += [f"{scope} {flag} has no reader" for scope, flag in mine if not is_read(flag)]
    out += [f"{scope} {flag} must stay unset" for scope, flag in mine if flag in MUST_STAY_UNSET]
    return out


# ------------------------------------------------------------------------------------------------------- what we set
def set_flags() -> dict[tuple[str, str], int]:
    out: Counter[tuple[str, str]] = Counter()
    for tag in asia.bodies():
        out.update((tag, flag) for flag in old.scalars(own(tag), "set_country_flag"))
    for name, body in effects().items():
        for scope in body:
            for node in walk_nodes([scope]):
                if node.key in ("set_global_flag", "set_country_flag"):
                    flag = first_scalar(children_of(node), "flag") if isinstance(node.value, list) else node.value
                    out["global" if node.key == "set_global_flag" else scope.key, flag] += 1
    return dict(out)


def flags_of_others() -> dict[tuple[str, str], str]:
    out = {}
    for row in json.loads(LEDGER.read_text(encoding="utf-8"))["flags"]:
        out[row["scope"], row["flag"]] = "the ledger"
    for tag, tree in getattr(startup, "OWN_TREES", {}).items():
        out.update({(tag, flag): "the focus trees" for flag in tree.flags.split()})
        out.update({("global", flag): "the focus trees" for flag in tree.global_flags.split()})
    return out


def ideas_at_start(tag: str) -> list[str]:
    active: list[str] = []
    for node in in_scope(tag):
        if node.key == "remove_ideas":
            gone = set(old.listed([node], "remove_ideas"))
            active = [idea for idea in active if idea not in gone]
        elif node.key == "add_ideas":
            for idea in old.listed([node], "add_ideas"):
                taken = old.slot(idea)
                active = [i for i in active if i != idea and (taken is None or old.slot(i) != taken)] + [idea]
    return active


def opinion(tag: str) -> tuple[float, float]:
    """The same sum as in test_v650_start1938_countries.py: its laws, spirits, leader, jobless and ruling party."""
    nodes, total = in_scope(tag), Counter()
    ideas = ideas_at_start(tag)
    for idea in ideas:
        if idea in old.advisors():
            for trait in old.advisors()[idea][2]:
                total.update(old.factors(old.traits()[trait]))
        else:
            total.update(old.factors(old.idea_categories()[idea][1]))
    for law in old.SPENDING_LAWS:
        if not any(idea.startswith(law) for idea in ideas):
            total.update(old.factors(old.idea_categories()[f"{law}_level_3"][1]))
    for trait in leader_traits(tag):
        total.update(old.factors(old.traits()[trait]))
    ruling = first_scalar(children_of(get_nodes(nodes, "set_politics")[-1]), "ruling_party")
    popularity = float(first_scalar(children_of(get_nodes(nodes, "set_popularities")[-1]), ruling)) / 100
    values = {}
    for node in get_nodes(nodes, "set_variable"):
        for part in children_of(node):
            values[part.key] = part.value
    jobless = float(values.get("current_unemployment", 0)) * (1 + float(values.get("unemployment_value_modifier", 0))) / 2
    stability = (float(old.scalars(nodes, "set_stability")[-1]) + total["stability_factor"] - jobless
                 + popularity * (old.POPULARITY_SHARE + total["party_popularity_stability_factor"]))
    war_support = float(old.scalars(nodes, "set_war_support")[-1]) + total["war_support_factor"]
    trees = from_the_trees(tag)
    return stability + trees[0], war_support + trees[1]


def leader_traits(tag: str) -> list[str]:
    roles = get_nodes(own(tag), "add_country_leader_role")
    if roles:
        parts = children_of(get_nodes(children_of(roles[-1]), "country_leader")[0])
        return [node.key or node.value for node in children_of(get_nodes(parts, "traits")[0])]
    party = first_scalar(children_of(get_nodes(in_scope(tag), "set_politics")[-1]), "ruling_party")
    gone = set(old.scalars(own(tag), "retire_character"))
    for name in old.scalars(in_scope(tag), "recruit_character"):
        for role in get_nodes(old.characters()[name], "country_leader"):
            if name not in gone and party_of(first_scalar(children_of(role), "ideology")) == party:
                return [n.key or n.value for block in get_nodes(children_of(role), "traits") for n in children_of(block)]
    return []


@lru_cache(maxsize=None)
def party_of(ideology: str) -> str | None:
    for path in old.merged("common/ideologies"):
        for root in parse_file(path):
            for party in children_of(root):
                for types in get_nodes(children_of(party), "types"):
                    if ideology in {n.key for n in children_of(types)}:
                        return party.key
    return None


def from_the_trees(tag: str) -> tuple[float, float]:
    """Stability and war support in the dynamic modifiers that the focus trees fill."""
    tree = getattr(startup, "OWN_TREES", {}).get(tag)
    fed: Counter[str] = Counter()
    for path in old.merged("common/dynamic_modifiers") if tree else ():
        for node in parse_file(path):
            for part in children_of(node):
                if part.key in ("stability_factor", "war_support_factor") and part.value in tree.values:
                    fed[part.key] += float(tree.values[part.value])
    return fed["stability_factor"], fed["war_support_factor"]


# -------------------------------------------------------------------------------------------------------------- tests
@skip_unless_assets(standalone=True)
class BodiesTest(unittest.TestCase):
    def test_every_country_of_the_theatre_has_a_block(self):
        expected = {*asia.JAPAN_SIDE, *asia.CHINA_SIDE, "XIK", "QIH", "NXA", "XIJ"}
        self.assertEqual(set(asia.bodies()), expected)

    def test_builder_accepts_every_body(self):
        found = [p for tag, lines in asia.bodies().items()
                 for p in builder.body_problems(old.world(), tag, "\n".join(lines) + "\n")]
        self.assertEqual(found, [])

    def test_builder_would_refuse_fields_of_a_history_file(self):
        self.assertTrue(list(builder.body_problems(old.world(), "CHI", "capital = 620\n")))

    def test_popularities_add_up(self):
        for tag in asia.bodies():
            for shares in get_nodes(own(tag), "set_popularities"):
                self.assertEqual(sum(float(n.value) for n in children_of(shares)), 100, tag)

    def test_ruling_party_can_be_seen(self):
        for tag in asia.bodies():
            nodes = in_scope(tag)
            party = first_scalar(children_of(get_nodes(nodes, "set_politics")[-1]), "ruling_party")
            shares = {n.key: float(n.value) for n in children_of(get_nodes(nodes, "set_popularities")[-1])}
            self.assertGreaterEqual(shares.get(party, 0), 40, tag)

    def test_subjects_write_their_party_after_the_overlord(self):
        for tag in asia.JAPAN_SIDE[1:]:
            self.assertTrue(get_nodes(own(tag), "set_politics"), tag)

    def test_capitals(self):
        wanted = {"CHI": 620, "PRC": 622, "MEN": 827, "SHX": 621, "XIK": 1035}
        for tag in asia.bodies():
            got = [first_scalar(children_of(n), "state") for n in get_nodes(own(tag), "set_capital")]
            self.assertEqual(got, [str(wanted[tag])] if tag in wanted else [], tag)

    def test_countries_without_a_pool_get_men(self):
        for tag in asia.bodies():
            men = [int(n) for n in old.scalars(own(tag), "add_manpower")]
            self.assertEqual(men, [asia.MANPOWER[tag]] if tag in asia.MANPOWER else [], tag)
        self.assertLessEqual({"N4A", *asia.COLLABORATORS}, set(asia.MANPOWER))

    def test_text_is_plain(self):
        for tag, lines in asia.bodies().items():
            self.assertTrue("\n".join(lines).isascii(), tag)


@skip_unless_assets(standalone=True)
class DiplomacyTest(unittest.TestCase):
    def test_order(self):
        self.assertEqual(order_problems(own("CHI"), own("JAP")), [])

    def test_order_check_finds_a_late_subject(self):
        late = [*own("JAP"), *parse_text("set_autonomy = { target = NCG autonomous_state = DHGE_AUTONOMY_Collaborator_State }")]
        self.assertEqual(order_problems(own("CHI"), late), ["JAP gets a subject after the war was declared"])

    def test_order_check_finds_a_member_before_the_front(self):
        early = [*parse_text("add_to_faction = PRC"), *own("CHI")]
        self.assertEqual(order_problems(early, own("JAP")), ["the front is founded once, and before anybody joins it"])

    def test_everybody_of_ruling_5_is_at_war(self):
        members = war_members(own("JAP"))
        self.assertEqual(members.pop("JAP"), {"CHI", "PRC"})
        for tag in asia.JAPAN_SIDE[1:]:
            self.assertEqual(members.pop(tag), {"CHI", "PRC"}, tag)
        # China and Yan'an are attacked themselves.
        self.assertEqual(members, {tag: {"JAP"} for tag in asia.CHINA_SIDE[2:]})

    def test_front_and_subjects(self):
        self.assertEqual(old.scalars(own("CHI"), "add_to_faction"), list(asia.CHINA_SIDE[1:]))
        levels = {n.value for path in old.merged("common/autonomous_states") for root in parse_file(path)
                  for n in get_nodes(children_of(root), "id")}
        got = {}
        for scope, nodes in (("JAP", in_scope("JAP")), ("CHI", in_scope("CHI"))):
            for node in get_nodes(walk_nodes(nodes), "set_autonomy"):
                parts = children_of(node)
                level = first_scalar(parts, "autonomous_state") or first_scalar(parts, "autonomy_state")
                self.assertIn(level, levels)
                got[first_scalar(parts, "target")] = level
        for tag in asia.COLLABORATORS:
            self.assertEqual(got[tag], "DHGE_AUTONOMY_Collaborator_State", tag)
        self.assertEqual(got["N4A"], "DHGE_AUTONOMY_Peoples_Republic")
        for tag in ("MAN", "SHX", "GXC", "YUN", "XIK", "QIH", "NXA"):
            self.assertIn(tag, got)
        self.assertNotIn("XIJ", {t for t in got if got[t] and t in old.scalars(own("CHI"), "set_autonomy")})

    def test_front_template_exists(self):
        names = {root.key for path in old.merged("common/factions/templates") for root in parse_file(path)}
        self.assertLessEqual(set(old.scalars(own("CHI"), "create_faction_from_template")), names)

    def test_cosmetic_tags_have_a_name(self):
        names = old.localised("simp_chinese") & old.localised("english")
        for tag in asia.bodies():
            for cosmetic in old.scalars(own(tag), "set_cosmetic_tag"):
                party = first_scalar(children_of(get_nodes(in_scope(tag), "set_politics")[-1]), "ruling_party")
                self.assertTrue({cosmetic, f"{cosmetic}_{party}"} & names, cosmetic)
        self.assertIn("MAN_fascist", names)

    def test_access_is_mutual_on_each_side(self):
        for tag, side in SIDES.items():
            pairs = {(n.key, guest) for n in own(tag) for guest in old.scalars(children_of(n), "give_military_access")}
            self.assertEqual(pairs, {(a, b) for a in side for b in side if a != b})


@skip_unless_assets(standalone=True)
class GovernmentTest(unittest.TestCase):
    def recruits(self, tag: str) -> set[str]:
        return set(old.scalars(in_scope(tag), "recruit_character"))

    def test_ministers_and_spirits(self):
        for tag in asia.bodies():
            held = old.listed(before(tag), "add_ideas")
            self.assertEqual(office_problems(own(tag), self.recruits(tag), held), [], tag)

    def test_office_check_finds_mistakes(self):
        nodes = parse_text("""add_ideas = { PRC_Zhou_Enlai_Deputy PRC_Zhu_De_CoArmy NO_SUCH_IDEA }
            remove_ideas = { PRC_Lin_Boqu_AM }""")
        found = office_problems(nodes, {"PRC_Zhou_Enlai"}, ["PRC_Mao_Zedong_Deputy"])
        self.assertEqual(len(found), 5, found)

    def test_every_law_group_is_filled_once(self):
        for tag in asia.bodies():
            groups = Counter(old.slot(i) for i in old.listed(own(tag), "add_ideas") if i not in old.advisors())
            for group, times in groups.items():
                if group and ("law" in group or group in ("foreign_policy", "domestic_policies")):
                    self.assertEqual(times, 1, f"{tag} {group}")

    def test_posts_filled_by_the_effect_are_free(self):
        """add_advisor_role with activate = yes does not send the holder home."""
        for tag, scope in self.scopes("DHGE_s38_world_asia_people_effect"):
            taken = {old.advisors()[i][1] for i in ideas_at_start(tag) if i in old.advisors()}
            for role in get_nodes(walk_nodes(children_of(scope)), "add_advisor_role"):
                parts = children_of(role)
                post = first_scalar(children_of(get_nodes(parts, "advisor")[0]), "slot")
                if first_scalar(parts, "activate") == "yes":
                    self.assertNotIn(post, taken, tag)
                    taken.add(post)

    def scopes(self, effect: str) -> list[tuple[str, Node]]:
        return [(n.key, n) for n in effects()[effect] if n.key in asia.bodies()]

    def test_roles_made_by_the_effect(self):
        tokens = [strip_quotes(n.value) for n in effect_nodes() if n.key == "idea_token"]
        self.assertEqual(len(tokens), len(set(tokens)))
        self.assertFalse(set(tokens) & set(old.advisors()), "a role of the character files")
        for tag, scope in self.scopes("DHGE_s38_world_asia_people_effect"):
            for node in walk_nodes(children_of(scope)):
                if any(child.key == "add_advisor_role" for child in children_of(node)):
                    self.assertIn(node.key, self.recruits(tag))
                if node.key == "traits":
                    self.assertLessEqual({n.key or n.value for n in children_of(node)}, set(old.traits()))

    def test_leaders(self):
        for tag in asia.bodies():
            for role in get_nodes(own(tag), "add_country_leader_role"):
                parts = children_of(role)
                name = first_scalar(parts, "character")
                self.assertIn(name, self.recruits(tag))
                leader = children_of(get_nodes(parts, "country_leader")[0])
                ideology = first_scalar(leader, "ideology")
                has = {first_scalar(children_of(r), "ideology") for r in get_nodes(old.characters()[name], "country_leader")}
                self.assertNotIn(ideology, has, f"{name}: promote_character is enough")
                traits = {n.key or n.value for n in children_of(get_nodes(leader, "traits")[0])}
                self.assertLessEqual(traits, set(old.traits()))
                self.assertEqual(party_of(ideology), first_scalar(
                    children_of(get_nodes(in_scope(tag), "set_politics")[-1]), "ruling_party"), tag)
                self.assertTrue(self.big_picture(tag, name), name)
                self.assertFalse([i for i in ideas_at_start(tag) if i in old.advisors() and old.advisors()[i][0] == name])

    def big_picture(self, tag: str, name: str) -> bool:
        portraits = children_of(get_nodes(old.characters()[name], "portraits")[0])
        portraits += [n for block in get_nodes(own(tag), "set_portraits") for n in children_of(block)]
        return any(get_nodes(children_of(civil), "large") for civil in get_nodes(portraits, "civilian"))

    def test_retired_people_hold_no_office(self):
        for tag in asia.bodies():
            for name in old.scalars(own(tag), "retire_character"):
                self.assertIn(name, self.recruits(tag))
                self.assertFalse([i for i in ideas_at_start(tag) if old.advisors().get(i, ("",))[0] == name])

    def test_stability_and_war_support(self):
        for tag, targets in TARGETS.items():
            for got, wanted in zip(opinion(tag), targets):
                self.assertAlmostEqual(got, wanted, delta=0.02, msg=f"{tag} {opinion(tag)}")

    def test_the_focus_trees_give_no_other_spirit(self):
        """The effect that loads the trees repeats the spirits of the focuses; the two lists have to agree."""
        trees = getattr(startup, "OWN_TREES", {})
        for tag in set(trees) & set(asia.bodies()):
            startup_only = {"DHGE_MAN_unified_standard_rail"}  # replaces a spirit that the startup file adds
            self.assertEqual(set(trees[tag].ideas.split()) - set(ideas_at_start(tag)) - startup_only, set(), tag)
            self.assertFalse(set(trees[tag].drop_ideas.split()) & set(ideas_at_start(tag)), tag)


@skip_unless_assets(standalone=True)
class TechnologyTest(unittest.TestCase):
    def known(self, tag: str) -> set[str]:
        return {n.key for block in get_nodes(before(tag), "set_technology") for n in children_of(block)}

    def given(self, tag: str) -> list[str]:
        return [n.key for block in get_nodes(own(tag), "set_technology") for n in children_of(block)]

    def test_technology_can_be_reached(self):
        for tag in asia.bodies():
            self.assertEqual(tech_problems(self.given(tag), self.known(tag)), [], tag)

    def test_check_finds_mistakes(self):
        found = tech_problems(["Fighter_1936", "Small_Arms_1900", "NO_SUCH_TECH", "Fighter_1940"], self.known("PRC"))
        self.assertTrue(any("follows none" in p for p in found), found)
        self.assertTrue(any("given twice" in p for p in found), found)
        self.assertTrue(any("does not exist" in p for p in found), found)
        self.assertTrue(any("is of 19" in p for p in found), found)

    def test_the_armies_can_be_equipped(self):
        try:
            import start1938_oob_asia as armies
        except ImportError:
            self.skipTest("the unit files are not written yet")
        for tag, needed in armies.required_techs().items():
            if tag in asia.bodies():
                self.assertEqual(needed - self.known(tag) - set(self.given(tag)), set(), tag)


@skip_unless_assets(standalone=True)
class FlagsTest(unittest.TestCase):
    def test_every_flag_once_and_with_a_reader(self):
        self.assertEqual(flag_problems(set_flags(), flags_of_others()), [])

    def test_check_finds_mistakes(self):
        found = flag_problems({("CHI", "DHGE_NO_SUCH_FLAG"): 1, ("CHI", "DHGE_CHI_burma_survey_done"): 2,
                               ("global", "DHGE_mengjiang_united"): 1},
                              {("CHI", "DHGE_CHI_burma_survey_done"): "somebody"})
        self.assertEqual(len(found), 4, found)

    def test_nothing_of_the_future_is_set_elsewhere(self):
        self.assertFalse({flag for _, flag in flags_of_others()} & MUST_STAY_UNSET)


@skip_unless_assets(standalone=True)
class EffectTest(unittest.TestCase):
    def test_file(self):
        raw = EFFECTS.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(raw.isascii())
        self.assertEqual(builder.check_brace_balance(raw.decode())[0], True)
        self.assertNotRegex(raw.decode(), r"[<>]=")

    def test_called_effects_exist(self):
        self.assertEqual({n.key for n in effects()["DHGE_s38_world_asia_start_effect"] if n.key != "log"} | {
            "DHGE_s38_world_asia_start_effect", "DHGE_s38_world_asia_first_hour_effect"}, set(effects()))

    def test_only_the_1938_start_calls_it(self):
        calls = [p for p in (MOD / "common").rglob("*.txt") if p != EFFECTS
                 and "DHGE_s38_world_asia_start_effect" in p.read_text(encoding="utf-8-sig", errors="replace")]
        self.assertLessEqual(set(calls), {CALLER})
        for path in calls:
            guarded = [n for n in walk_nodes(parse_file(path)) if n.key == "if"
                       and any(old.scalars(children_of(x), "DHGE_start_1938") == ["yes"]
                               for x in get_nodes(children_of(n), "limit"))]
            inside = sum(1 for n in guarded for x in children_of(n) if x.key == "DHGE_s38_world_asia_start_effect")
            self.assertEqual(inside, 1)

    def test_provinces_lie_in_their_states(self):
        world, seen = old.world(), 0
        for scope in effect_nodes():
            if not (scope.key or "").isdigit() or not isinstance(scope.value, list):
                continue
            self.assertIn(int(scope.key), world.states)
            for node in walk_nodes(children_of(scope)):
                if node.key in ("province", "prioritize_location"):
                    self.assertEqual(world.state_of[int(node.value)], int(scope.key))
                    seen += 1
        self.assertEqual(seen, 12)

    def test_railways_run_over_land(self):
        paths = [[n.key or n.value for n in children_of(p)] for p in effect_nodes() if p.key == "path"]
        self.assertEqual(paths, [["11916", "7094", "7222"], ["4174", "4634", "1034", "1575"]])
        for path in paths:
            for prov in path:
                self.assertEqual(old.world().provinces[int(prov)][0], "land")

    def test_state_modifiers_exist(self):
        known = {n.key for path in old.merged("common/dynamic_modifiers") for n in parse_file(path)}
        used = {first_scalar(children_of(n), "modifier") for n in effect_nodes() if n.key == "add_dynamic_modifier"}
        self.assertEqual(len(used), 3)
        self.assertLessEqual(used, known)

    def test_spirits_and_pictures_exist(self):
        for node in effect_nodes():
            if node.key == "add_ideas":
                self.assertIn(node.value, old.idea_categories())
        sprites = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "interface").rglob("*.gfx"))
        for name in (strip_quotes(n.value) for n in effect_nodes() if n.key in ("small", "large")):
            self.assertIn(f'"{name}"', sprites)

    def test_variables_have_readers(self):
        names = {part.key for n in effect_nodes() if n.key == "set_variable" for part in children_of(n)}
        for name in names:
            if not name.startswith("faction_"):
                self.assertGreater(len(re.findall(rf"\b{re.escape(name.removeprefix('global.'))}\b", mod_text())), 1, name)

    def test_the_focus_trees_set_no_value_of_ours(self):
        names = {part.key for n in effect_nodes() if n.key == "set_variable" for part in children_of(n)}
        for tag, tree in getattr(startup, "OWN_TREES", {}).items():
            self.assertFalse(names & set(tree.values), tag)

    def test_japanese_factions_share_all_influence(self):
        values = {part.key: float(part.value) for n in effects()["DHGE_s38_world_asia_first_hour_effect"][0].value
                  if n.key == "set_variable" for part in children_of(n)}
        influence = {k: v for k, v in values.items() if "influence" in k}
        self.assertEqual({k.rpartition("_")[2] for k in influence}, {"7", "8", "9", "10", "25", "26"})
        self.assertEqual(sum(influence.values()), 100)
        self.assertTrue(all(0 < v <= 100 for v in values.values()))
        startup_text = (MOD / "common/on_actions/DH_on_startup.txt").read_text(encoding="utf-8-sig")
        for name in values:
            self.assertIn(f"set_variable = {{ {name} = ", startup_text, "the 1933 value is gone: this must go too")

    def test_only_a_player_gets_the_divisions_of_the_landing(self):
        branch = children_of(effects()["DHGE_s38_world_asia_player_effect"][0])[0]
        self.assertEqual(first_scalar(children_of(get_nodes(children_of(branch), "limit")[0]), "is_ai"), "no")
        text = EFFECTS.read_text(encoding="utf-8")
        self.assertEqual(text.count("create_unit = {"), 2)
        names = (MOD / "common/units/names_divisions/JAP_names_divisions.txt").read_text(encoding="utf-8-sig")
        for number, crest in ((18, "Kiku"), (104, "Otori")):
            self.assertIn(f"Dai {number} Shidan ({crest})", text)
            self.assertRegex(names, rf'\b{number} = {{ "Dai %d Shidan \({crest}\)" }}')

    def test_the_five_puppets_cannot_be_annexed(self):
        blocks = [n for n in effects()["DHGE_s38_world_asia_values_effect"] if n.key == "every_country"]
        self.assertEqual(len(blocks), 1)
        limit = get_nodes(children_of(blocks[0]), "limit")[0]
        self.assertEqual({n.value for n in walk_nodes(children_of(limit)) if n.key == "tag"}, set(asia.COLLABORATORS))
        self.assertIn("NOT = { has_country_flag = DHGE_managed_puppet has_country_flag = DHGE_v401_axis_puppet }",
                      (MOD / "common/decisions/DHGE_annexations_decisions.txt").read_text(encoding="utf-8-sig"))

    def test_flags_with_an_end_date(self):
        timed = {first_scalar(children_of(n), "flag"): int(first_scalar(children_of(n), "days"))
                 for n in effect_nodes()
                 if n.key in ("set_global_flag", "set_country_flag") and isinstance(n.value, list)}
        self.assertEqual(timed, {"DHGE_mengjiang_joint_cd": 330, "DHGE_v510_lsw_queued": 95, "DHGE_v510_lpa_queued": 180,
                                 "DHGE_jap_landing_busy": 14})


if __name__ == "__main__":
    unittest.main()
