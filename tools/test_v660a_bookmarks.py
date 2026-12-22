"""B01. Validate direct technology grants independently of the visible country list."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest

from tools import build_1946_bookmark, build_1950_bookmark
from tools.bookmark_industry import preserve_industry_route, technology_packs
from tools.dhge_v630_gencheck import Overlay, capture_writes
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
SKILLED = "Skilled_Workforce"
MASS = "Mass_Production"


def grants(nodes, date):
    known = set()
    for pack in technology_packs(nodes, date):
        for tech in children_of(pack):
            if tech.value == "1":
                known.add(tech.key)
            elif tech.value == "0":
                known.discard(tech.key)
    return known


class BookmarkIndustry(unittest.TestCase):
    def test_all_countries_all_bookmarks(self):
        dates = {tuple(map(int, n.value.split(".")))[:3]
                 for p in (MOD / "common/bookmarks").glob("*.txt")
                 for n in walk_nodes(parse_file(p)) if n.key == "date"}
        self.assertTrue({(1933, 1, 1), (1946, 1, 1), (1950, 1, 1)} <= dates)
        pairs = {frozenset((tech.key, other.key))
                 for p in (MOD / "common/technologies").glob("*.txt")
                 for group in get_nodes(parse_file(p), "technologies")
                 for tech in children_of(group)
                 for xor in get_nodes(children_of(tech), "XOR") for other in children_of(xor)}
        self.assertIn({MASS, SKILLED}, pairs)
        countries = list((MOD / "history/countries").glob("*.txt"))
        self.assertTrue(countries)
        for p in countries:
            nodes = parse_file(p)
            for date in dates:
                techs = grants(nodes, date)
                self.assertFalse([pair for pair in pairs if pair <= techs], (p.name, date))

    def test_existing_route_and_uncommitted_default(self):
        body = build_1946_bookmark.TECH_PACK_1945
        base = "# Skilled_Workforce = 1\nset_technology = { Skilled_Workforce = 0 }"
        history = base + "\n1947.1.1 = { set_technology = { Skilled_Workforce = 1 } }"
        self.assertEqual(preserve_industry_route(history, body, (1946, 1, 1)), body)
        kept = preserve_industry_route(history, body, (1950, 1, 1))
        self.assertEqual(kept, body.replace("\t\tMass_Production = 1\n", ""))

    def test_grants_follow_the_start_date_inside_if(self):
        nodes = parse_text(
            "set_technology = { A = 1 }\n"
            "if = { limit = { has_start_date < 1936.01.02 } set_technology = { B = 1 } }\n"
            "1938.9.28 = {\n"
            "\tset_technology = { C = 1 }\n"
            "\tif = { limit = { has_start_date > 1938.9.1 NOT = { has_start_date > 1938.12.31 } }"
            " set_technology = { D = 1 A = 0 } }\n"
            "}\n"
            "1946.1.1 = { set_technology = { E = 1 } }"
        )
        for date, expected in (((1933, 1, 1), "AB"), ((1938, 9, 28), "CD"), ((1946, 1, 1), "ACE"), ((1950, 1, 1), "ACE")):
            self.assertEqual(grants(nodes, date), set(expected), date)

    def test_undecidable_technology_guard_is_refused(self):
        for text in (
            "if = { limit = { has_dlc = X } set_technology = { A = 1 } }",
            "if = { set_technology = { A = 1 } }",
            "if = { limit = { has_start_date < 1939.1.1 } } else = { set_technology = { A = 1 } }",
        ):
            with self.assertRaises(ValueError, msg=text):
                technology_packs(parse_text(text), (1938, 9, 28))
        self.assertEqual(technology_packs(parse_text("if = { limit = { has_dlc = X } add_ideas = Y }"), (1938, 9, 28)), [])

    def test_guarded_1938_route_does_not_reach_later_starts(self):
        body = build_1950_bookmark.TECH_PACK_1950
        guarded = "1938.9.28 = { if = { limit = { has_start_date < 1939.1.1 } set_technology = { Skilled_Workforce = 1 } } }"
        self.assertEqual(preserve_industry_route(guarded, body, (1950, 1, 1)), body)
        self.assertNotIn(MASS, preserve_industry_route(guarded, body, (1938, 9, 28)))

    def test_both_generators_keep_initial_choice(self):
        for gen, year in ((build_1946_bookmark, 1946), (build_1950_bookmark, 1950)):
            overlay = Overlay()
            with capture_writes(overlay), redirect_stdout(StringIO()):
                gen.update_country_histories()
            self.assertFalse(overlay.refusals)
            preserved = set()
            for key, raw in overlay.files.items():
                path = overlay.display[key]
                if path.parent != gen.MOD_COUNTRIES_DIR:
                    continue
                before = grants(parse_file(path), (1933, 1, 1))
                now = grants(parse_text(raw.decode("utf-8-sig")), (year, 1, 1))
                if SKILLED in before:
                    self.assertIn(SKILLED, now, path.name)
                    self.assertNotIn(MASS, now, path.name)
                    preserved.add(path.name[:3])
            self.assertIn("ITA", preserved)

    def test_jumpstart_requires_no_skilled_workforce(self):
        effects = parse_file(MOD / "common/scripted_effects/DHGE_act2_setup_effects.txt")
        effect, = get_nodes(effects, "DHGE_act2_grant_1945_tech_pack_effect")
        self.assertEqual(len(get_nodes(walk_nodes([effect]), MASS)), 1)
        guard, = get_nodes(children_of(effect), "if")
        limit, = get_nodes(children_of(guard), "limit")
        deny, = get_nodes(children_of(limit), "NOT")
        self.assertEqual(first_scalar(children_of(deny), "has_tech"), SKILLED)
        self.assertEqual(grants(children_of(guard), (1946, 1, 1)), {MASS})
