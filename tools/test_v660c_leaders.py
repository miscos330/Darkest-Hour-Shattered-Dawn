"""A promoted leader should not need their own vacant deputy seat to keep a mandate."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
FOCUS = MOD / "common/national_focus"


def one(n, key):
    child, = get_nodes(children_of(n), key)
    return child


def val(n, key):
    return first_scalar(children_of(n), key)


def reward(file, focus):
    root, = parse_file(FOCUS / file)
    action, = [n for n in get_nodes(children_of(root), "focus") if val(n, "id") == focus]
    return one(action, "completion_reward")


class CabinetHandover(unittest.TestCase):
    def test_deputy_handover(self):
        for file, focus, token in (
            ("DHGE_jap_focus.txt", "DHGE_JAP_red_sun", "JAP_Kyuichi_Tokuda"),
            ("DHGE_sa_focus.txt", "DHGE_sa_strasser_ascendancy", "GER_Gregor_Strasser"),
        ):
            body = reward(file, focus)
            nodes = list(walk_nodes([body]))
            promote, = get_nodes(nodes, "promote_character")
            self.assertEqual(promote.value if isinstance(promote.value, str) else val(promote, "character"), token)
            deputy = token + "_Deputy"
            self.assertNotIn(deputy, [n.value for n in get_nodes(nodes, "activate_advisor")])
            remove, = [b for b in get_nodes(children_of(body), "if") if val(b, "deactivate_advisor") == deputy]
            self.assertEqual(val(one(remove, "limit"), "has_idea"), deputy)
            self.assertLess(remove.start, promote.start)
            if token.startswith("JAP"):
                self.assertGreater(one(body, "mark_focus_tree_layout_dirty").start, promote.start)
                self.assertEqual(val(body, "DHGE_JAP_spawn_red_guards_effect"), "yes")
            else:
                self.assertIn(token + "_AM", [n.value for n in get_nodes(nodes, "activate_advisor")])
                self.assertEqual(val(body, "add_ideas"), "DHGE_sa_strasser_state")
                self.assertEqual(val(reward(file, "DHGE_sa_secure_the_chancellery"), "activate_advisor"),
                                 "GER_Ernst_Rohm_CoStaff")
                self.assertIn(deputy, [n.value for n in get_nodes(children_of(
                    reward(file, "DHGE_sa_secure_the_chancellery")), "activate_advisor")])

    def test_tokuda_term_checks_actual_office(self):
        root, = parse_file(FOCUS / "DHGE_jap_focus.txt")
        self.assertIn("DHGE_TERM_JAP_tokuda_root", [n.value for n in get_nodes(children_of(root), "shared_focus")])
        terms = {val(n, "id"): n for n in parse_file(FOCUS / "DHGE_v320_wave1_term_focuses.txt")
                 if (val(n, "id") or "").startswith("DHGE_TERM_JAP_tokuda_")}
        self.assertEqual(len(terms), 3)
        for name, term in terms.items():
            self.assertEqual(val(term, "cancel_if_invalid"), "yes")
            self.assertEqual(val(term, "continue_if_invalid"), "no")
            for key in (("allow_branch", "available") if name.endswith("_root") else ("available",)):
                office = one(one(term, key), "OR")
                self.assertEqual(val(office, "has_idea"), "JAP_Kyuichi_Tokuda_Deputy")
                current = one(office, "AND")
                self.assertEqual(val(current, "has_country_flag"), "DHGE_JAP_red_active")
                leader = one(current, "has_country_leader")
                self.assertEqual((val(leader, "character"), val(leader, "ruling_only")), ("JAP_Kyuichi_Tokuda", "yes"))
