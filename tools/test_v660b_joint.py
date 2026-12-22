"""Keep the Warsaw Pact research descriptions in sync with actual joint rewards."""
from pathlib import Path
import unittest

from tools.check_mod import parse_loc_file_strict
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file

MOD = Path(__file__).resolve().parents[1] / "mod"
PROJECTS = {
    "kalashnikov_std": ("infantry_weapons", "步兵武器", "army_experience", "陆军经验"),
    "t55_mass_line": ("armor", "装甲", "random_owned_controlled_state", "军用工厂"),
    "mig_licensing": ("air_equipment", "航空装备", "air_experience", "空军经验"),
}
SPIRIT = "DHGE_v490_wp_unified_command"


def one(node, key):
    item, = get_nodes(children_of(node), key)
    return item


def field(node, key):
    return first_scalar(children_of(node), key)


class JointResearch(unittest.TestCase):
    def test_actual_rewards_and_bilingual_descriptions(self):
        focuses = {field(f, "id"): f for f in parse_file(
            MOD / "common/national_focus/DHGE_v490_coldwar_joint_trees.txt") if f.key == "joint_focus"}
        for lang in ("simp_chinese", "english"):
            path = MOD / f"localisation/{lang}/DHGE_v490_coldwar2_l_{lang}.yml"
            _, _, labels, bad = parse_loc_file_strict(path)
            self.assertIsNone(bad)
            self.assertTrue(labels[SPIRIT])
            cn = lang == "simp_chinese"
            for suffix, (category, cname, extra, extra_cn) in PROJECTS.items():
                key = "DHGE_JF_wp_" + suffix
                with self.subTest(focus=key, language=lang):
                    self.assertNotRegex(labels[key].lower(), "许可|特许|量产|licens|production")
                    origin, member, shared, caveat = labels[key + "_desc"].split("\\n")
                    self.assertIn("发起国" if cn else "Initiator", origin)
                    self.assertIn("其他参与国" if cn else "Other participants", member)
                    self.assertIn(f"${SPIRIT}$", shared)
                    self.assertIn("不叠加" if cn else "already have", shared)
                    self.assertIn("不提供装备图纸或生产许可" if cn else "no equipment blueprints or production licenses", caveat)
                    for role, line in (("originator", origin), ("member", member)):
                        effects = one(focuses[key], "completion_reward_joint_" + role)
                        keys = ["add_tech_bonus", "if"] + ([extra] if role == "originator" else [])
                        self.assertCountEqual([n.key for n in children_of(effects)], keys)
                        grant = one(effects, "if")
                        self.assertEqual(field(one(one(grant, "limit"), "NOT"), "has_idea"), SPIRIT)
                        self.assertEqual(field(grant, "add_ideas"), SPIRIT)
                        bonus = one(effects, "add_tech_bonus")
                        self.assertEqual(field(bonus, "category"), category)
                        self.assertEqual(field(bonus, "uses"), "1")
                        self.assertIn("1 次" if cn else "One ", line)
                        self.assertIn(cname if cn else category.replace("_", " "), line)
                        self.assertIn(format(float(field(bonus, "bonus")), ".0%"), line)
                    initiator = one(focuses[key], "completion_reward_joint_originator")
                    if category == "armor":
                        state = one(initiator, extra)
                        self.assertEqual(field(state, "add_extra_state_shared_building_slots"), "1")
                        build = one(state, "add_building_construction")
                        self.assertEqual([field(build, k) for k in ("type", "level", "instant_build")],
                                         ["arms_factory", "1", "yes"])
                        extra_en = "military factory"
                        self.assertIn("1 个建筑位" if cn else "one building slot", origin)
                    else:
                        self.assertIn(field(initiator, extra), origin)
                        extra_en = extra.replace("_", " ")
                    self.assertIn(extra_cn if cn else extra_en, origin)
                    self.assertNotIn(extra_cn if cn else extra_en, member)
