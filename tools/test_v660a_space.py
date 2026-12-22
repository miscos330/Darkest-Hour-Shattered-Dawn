"""Replay the shipped Space Race award branches without running the game."""
from pathlib import Path
import unittest

from tools.build_v600_gen4_tech_doctrines import build_v600_special_projects
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"
PROJECTS = MOD / "common/special_projects/projects/DHGE_v600_projects.txt"
ENROLL = "DHGE_v290_space_enroll_effect"
AWARD = "DHGE_v660a_space_award_effect"
PROGRESS = "DHGE_space_progress"
PENDING = "DHGE_v660a_space_pending"


def one(node, key):
    result, = get_nodes(children_of(node), key)
    return result


class SpaceAwards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = {n.key: n for n in parse_file(MOD / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt")}
        cls.projects = parse_file(PROJECTS)
        shuttle, = [n for n in cls.projects if n.key.endswith("_reusable_space_shuttle")]
        cls.shuttle = one(one(one(shuttle, "project_output"), "country_effects"), "hidden_effect")

    def replay(self, operations, stage=0, progress=0, enrolled=False):
        state = {"DHGE_space_stage": stage, PROGRESS: progress, "DHGE_space_posture": 2}
        flags = {"DHGE_space_enrolled"} if enrolled else set()

        def matches(test):
            k, v = test.key, test.value
            if k == "NOT":
                return not matches(v[0])
            if k == "has_country_flag":
                return v in flags
            if k == "has_variable":
                return v in state
            if k == "check_variable":
                c, = v
                self.assertEqual(c.op, "<")
                return state[c.key] < int(c.value)
            self.fail(k)

        def apply(block):
            taken = False
            for n in children_of(block):
                k, v = n.key, n.value
                if k in ("if", "else_if"):
                    if k == "else_if" and taken:
                        continue
                    cond = one(n, "limit")
                    if one_test := get_nodes(children_of(cond), "OR"):
                        self.assertIn("DHGE_space_posture", str(one_test))
                        continue
                    taken = all(matches(t) for t in children_of(cond))
                    if taken:
                        apply(n)
                elif k in ("set_variable", "set_temp_variable", "add_to_variable"):
                    var, = v
                    value = state[var.value] if var.value in state else int(var.value)
                    state[var.key] = value + (state.get(var.key, 0) if k == "add_to_variable" else 0)
                elif k == "set_country_flag":
                    flags.add(v)
                elif k == "clear_variable":
                    del state[v]
                elif k == "clamp_variable":
                    var = first_scalar(v, "var")
                    state[var] = max(int(first_scalar(v, "min")), min(int(first_scalar(v, "max")), state[var]))
                elif k == AWARD:
                    apply(self.effects[k])
                elif k in ("add_political_power", "add_tech_bonus"):
                    state[k] = state.get(k, 0) + (int(v) if k == "add_political_power" else 1)
                elif k not in ("limit", "add_ideas", "add_money_with_tooltip_effect", "DHGE_v290_mark_all_guis_dirty_effect"):
                    self.fail(k)

        for op in operations:
            apply(self.effects[ENROLL] if op == "E" else self.shuttle)
        return state

    def test_first_enrollment_and_repeated_callbacks(self):
        bank = self.replay("SS")
        self.assertEqual((bank[PENDING], bank[PROGRESS]), (45, 0))
        for seq in ("SE", "ES", "SSEE", "EESESS"):
            s = self.replay(seq)
            self.assertNotIn(PENDING, s)
            self.assertEqual((s[PROGRESS], s["add_political_power"], s["add_tech_bonus"]), (65, 85, 1))

    def test_limit_and_completion(self):
        for progress in (55, 80, 100):
            s = self.replay("SS", stage=11, progress=progress, enrolled=True)
            self.assertEqual((s[PROGRESS], s["DHGE_act2_gui_dirty"]), (100, 1))
        s = self.replay("SS", stage=12, enrolled=True)
        self.assertEqual((s[PROGRESS], s["add_political_power"], s["add_tech_bonus"]), (0, 120, 1))
        self.assertNotIn(PENDING, s)

    def test_national_rewards(self):
        for tag, count in {"eng": 1, "fra": 1, "chi": 1, "prc": 3, "usa": 6, "sov": 9}.items():
            nodes = list(walk_nodes(parse_file(MOD / f"common/national_focus/DHGE_act2_yalta_{tag}_focus.txt")))
            self.assertEqual(len(get_nodes(nodes, AWARD)), count, tag)
            self.assertEqual(len(get_nodes(nodes, "DHGE_t_sp_gain")), count, tag)
            self.assertFalse(get_nodes(nodes, PROGRESS), tag)

    def test_generated_designer_rewards_and_translations(self):
        en, cn = {}, {}
        self.assertEqual(build_v600_special_projects(en, cn), PROJECTS.read_text("utf-8-sig"))
        self.assertEqual(len(self.projects), 6)
        self.assertEqual(en.keys(), cn.keys())
        for lang, mapping in (("english", en), ("simp_chinese", cn)):
            loc = (MOD / f"localisation/{lang}/DHGE_v600_gen4_l_{lang}.yml").read_text("utf-8-sig")
            for key, label in mapping.items():
                self.assertIn(f' {key}:0 "{label}"', loc)
            for project in self.projects:
                output = one(project, "project_output")
                module = one(output, "enable_equipment_modules")
                dlc = first_scalar(children_of(one(module, "limit")), "has_dlc")
                country = one(output, "country_effects")
                limit = one(one(country, "if"), "limit")
                self.assertEqual(first_scalar(children_of(limit), "has_dlc"), dlc)
                self.assertEqual(bool(get_nodes(children_of(limit), "NOT")), dlc != "Man the Guns")
                self.assertIn(dlc, mapping[project.key + "_locked_tt"])
                names = [n.key or n.value for n in children_of(module) if n.key != "limit"]
                self.assertIn("$" + names[0] + "$", mapping[project.key + "_module_tt"])
                base = one(one(country, "hidden_effect"), "if")
                self.assertEqual(one(one(one(base, "limit"), "NOT"), "has_country_flag").value, one(base, "set_country_flag").value)
                bonus = one(base, "add_tech_bonus")
                self.assertEqual((one(bonus, "uses").value, one(bonus, "bonus").value), ("2", "0.50"))
                self.assertIn("+50%", mapping[project.key + "_effect_tt"])
