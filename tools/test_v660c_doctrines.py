"""Modern doctrine unlocks, mastery sources and the actual generated player text."""
from pathlib import Path
import re
import unittest

from tools.build_v600_gen4_tech_doctrines import build_subdoctrines
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"


def one(node, key):
    match, = get_nodes(children_of(node), key)
    return match


def value(node, key):
    return first_scalar(children_of(node), key)


def tokens(node):
    return {child.key for child in children_of(node)}


class ModernDoctrines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        common = MOD / "common"
        cls.en, cls.cn = {}, {}
        cls.files = build_subdoctrines(cls.en, cls.cn)
        cls.docs = {n.key: n for f in cls.files for n in parse_file(MOD / f)}
        cls.tracks = {n.key: n for f in (common / "doctrines/tracks").glob("*.txt") for n in parse_file(f)}
        cls.techs = {n.key: n for f in (common / "technologies").glob("*.txt")
                     for block in parse_file(f) for n in children_of(block) if isinstance(n.value, list)}

    def test_available_requires_reachable_technology(self):
        incoming = {n.value for n in walk_nodes(self.techs.values()) if n.key == "leads_to_tech"}
        self.assertEqual(len(self.docs), 12)
        for key, doc in self.docs.items():
            with self.subTest(key=key):
                gate, = children_of(one(doc, "available"))
                self.assertEqual((gate.key, gate.op), ("has_tech", "="))
                self.assertIn(gate.value, incoming)
                tech = self.techs[gate.value]
                self.assertIn("folder", tokens(tech))
                self.assertNotIn("allow", tokens(tech))
                self.assertIn(int(value(tech, "start_year")), range(1953, 1965))
                self.assertEqual(value(doc, "xp_cost"), "95")
                self.assertEqual([value(r, "mastery") for r in children_of(one(doc, "rewards"))], ["60", "75", "90"])

    def test_generated_sources_and_bilingual_guide(self):
        for name, source in self.files.items():
            self.assertEqual((MOD / name).read_text("utf-8-sig"), source)
        for lang, text in (("english", self.en), ("simp_chinese", self.cn)):
            folder = MOD / "localisation" / lang
            loc = (folder / f"DHGE_v600_gen4_l_{lang}.yml").read_text("utf-8-sig").splitlines()
            for k, v in text.items():
                self.assertIn(f' {k}:0 "{v}"', loc)
            required = {value(one(d, "available"), "has_tech") for d in self.docs.values()}
            pattern = re.compile(r'^\s*(' + "|".join(map(re.escape, required)) + r'):\d*\s+"[^"]+"', re.M)
            for path in folder.rglob("*.yml"):
                required.difference_update(pattern.findall(path.read_text("utf-8-sig")))
                if not required:
                    break
            self.assertFalse(required)
            for doc in self.docs.values():
                desc = text[value(doc, "description")].split(r"\n")
                self.assertIn("$" + value(one(doc, "available"), "has_tech") + "$", desc[0])
                self.assertIn("掌握来源" if lang == "simp_chinese" else "Mastery from", desc[1])

    def test_air_tracks_and_both_production_modes(self):
        tracks = [value(n, "track") for n in self.docs.values() if value(n, "xp_type") == "air"]
        self.assertCountEqual(tracks, ["fighter_aircraft", "medium_aircraft", "strike_aircraft", "heavy_aircraft"])
        for name, included, excluded in (("armored_cas_tankbusters", "cas", "tactical_bomber"),
                                         ("wild_weasel_sead", "tactical_bomber", "cas")):
            doc = self.docs["dhge_subdoc_" + name]
            sources = tokens(one(one(self.tracks[value(doc, "track")], "mastery"), "equipment"))
            self.assertIn(included, sources)
            self.assertNotIn(excluded, sources)
            self.assertNotIn("mastery", tokens(doc))
        equipment = {n.key: n for f in (MOD / "common/units/equipment").glob("*.txt")
                     for block in parse_file(f) for n in children_of(block)}
        for model in ("dhge_cas_diy_1961", "dhge_cas_equipment_1961"):
            base = equipment[value(equipment[model], "archetype")]
            self.assertIn("cas", tokens(one(base, "type")))
            self.assertIn("cas", tokens(one(base, "allow_mission_type")))

    def test_submarines_and_special_forces(self):
        doc = self.docs["dhge_subdoc_arctic_ssbn_bastion"]
        self.assertEqual(value(doc, "track"), "submarines")
        self.assertIn("submarine", tokens(doc))
        self.assertIn("naval_coordination", {n.key for n in walk_nodes([one(doc, "rewards")])})
        self.assertIn("不解锁核打击", self.cn[value(doc, "description")])
        self.assertIn("Conventional and nuclear submarines", self.en[value(doc, "description")])
        for name, tech in (("counter_terror_direct_action", "DHGE_Special_Operations_1953"),
                           ("spetsnaz_deep_interdiction", "DHGE_LRRP_Recon_1961")):
            doc = self.docs["dhge_subdoc_" + name]
            self.assertEqual(value(one(doc, "available"), "has_tech"), tech)
            self.assertEqual(tokens(one(doc, "track")), {"special_forces_first", "special_forces_second"})
            self.assertEqual(tokens(one(one(doc, "mastery"), "categories")), {"category_special_forces"})

