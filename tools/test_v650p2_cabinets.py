"""Cabinet events must work both before and after a focus grants a leader role."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm

MOD = cm.PROJECT_ROOT / "mod"
CONSERVATIVE = "authoritarian_conservatism"
ULTRA = "ultranationalism"
APPOINTMENTS = {
    "JAP_Teijin_Incident.4": ("JAP_Keisuke_Okada", CONSERVATIVE),
    "JAP_Hirota_Cabinet.4": ("JAP_Koki_Hirota", CONSERVATIVE),
    "JAP_Hayashi_Cabinet.6": ("JAP_Senjuro_Hayashi", CONSERVATIVE),
    "JAP_Hayashi_Cabinet.10": ("JAP_Fumimaro_Konoe", CONSERVATIVE),
    "JAP_Hiranuma_Cabinet.1": ("JAP_Hiranuma_Kiichiro", CONSERVATIVE),
    "JAP_Abe_Cabinet.1": ("JAP_Nobuyuki_Abe", CONSERVATIVE),
    "JAP_Yonai_Cabinet.1": ("JAP_Mitsumasa_Yonai", CONSERVATIVE),
    "JAP_Second_Konoe_Cabinet.1": ("JAP_Fumimaro_Konoe", ULTRA),
    "JAP_Tojo_Cabinet.1": ("JAP_Hideki_Tojo", ULTRA),
    "JAP_Tojo_Cabinet.2": ("JAP_Vacant", ULTRA),
    "JAP_Koiso_Cabinet.1": ("JAP_Kuniaki_Koiso", ULTRA),
    "JAP_Koiso_Cabinet.2": ("JAP_Kantaro_Suzuki", ULTRA),
    "JAP_Wartime_Tree_Events.4": ("JAP_Hideki_Tojo", "fascism"),
}


def scalar(node, key):
    return cm.first_scalar(cm.children_of(node), key)


def block(node, key):
    result, = cm._v660_block(node, key)
    return result


class JapaneseCabinets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = cm.parse_file(MOD / "events/JAP_events.txt")
        cls.options = {scalar(e, "id"): block(e, "option") for e in src
                       if e.key == "country_event" and scalar(e, "id") in APPOINTMENTS}

    def test_promote_exact_role_or_create_once(self):
        self.assertEqual(set(self.options), set(APPOINTMENTS))
        for event, (person, ideology) in APPOINTMENTS.items():
            with self.subTest(event=event):
                scope = self.options[event]
                if event == "JAP_Hayashi_Cabinet.6":
                    scope = block(scope, "if")
                    self.assertEqual(scalar(block(scope, "limit"), "has_character"), person)
                if event in ("JAP_Tojo_Cabinet.2", "JAP_Koiso_Cabinet.2"):
                    scope = block(scope, "hidden_effect")
                nodes = cm.children_of(scope)
                branches = [n for n in nodes if n.key in ("if", "else") and
                            (cm._v660_block(n, "promote_character") or cm._v660_block(n, "add_country_leader_role"))]
                self.assertEqual([n.key for n in branches], ["if", "else"])
                check, fallback = branches
                self.assertEqual(nodes.index(fallback), nodes.index(check) + 1)
                self.assertEqual(scalar(block(block(check, "limit"), person), "has_ideology"), ideology)
                promote = block(check, "promote_character")
                self.assertEqual((scalar(promote, "character"), scalar(promote, "ideology")), (person, ideology))
                create = block(fallback, "add_country_leader_role")
                self.assertEqual((scalar(create, "character"), scalar(create, "promote_leader")), (person, "yes"))
                self.assertEqual(scalar(block(create, "country_leader"), "ideology"), ideology)
                self.assertEqual(sum(n.key == "add_country_leader_role" for n in cm.walk_nodes(nodes)), 1)

    def test_yonai_and_second_konoe_follow_up_survives_either_branch(self):
        yonai = self.options["JAP_Yonai_Cabinet.1"]
        next_event = block(block(yonai, "hidden_effect"), "country_event")
        self.assertEqual((scalar(next_event, "id"), scalar(next_event, "days")), ("JAP_Yonai_Cabinet.2", "90"))
        konoe = self.options["JAP_Second_Konoe_Cabinet.1"]
        self.assertEqual(scalar(konoe, "remove_ideas"), "JAP_The_Fading_Ballot_Box")
        politics = block(block(konoe, "hidden_effect"), "set_politics")
        self.assertEqual((scalar(politics, "ruling_party"), scalar(politics, "elections_allowed")), ("fascist", "no"))
