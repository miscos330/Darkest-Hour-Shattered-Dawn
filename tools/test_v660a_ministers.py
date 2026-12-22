"""Offline contracts for the three cabinet transitions under review."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"


def one(n, key):
    child, = get_nodes(children_of(n), key)
    return child


def named(path, key):
    node, = get_nodes(walk_nodes(parse_file(MOD / path)), key)
    return node


def scalar(n, key):
    return first_scalar(children_of(n), key)


class Ministers(unittest.TestCase):
    def test_schleicher_vacates_own_deputy_role_before_promotion(self):
        events = parse_file(MOD / "events/DHGE_v520_schleicher_1933_events.txt")
        first, = (n for n in events if scalar(n, "id") == "DHGE_schleicher_1933.1")
        refuse, survive = get_nodes(children_of(first), "option")
        self.assertFalse(get_nodes(walk_nodes([refuse]), "deactivate_advisor"))
        person = "GER_Kurt_von_Schleicher"
        branch, = (n for n in get_nodes(children_of(survive), "if")
                   if scalar(one(n, "limit"), "has_character") == person)
        vacate, promote = get_nodes(children_of(branch), "if")
        slot = one(one(vacate, "limit"), person)
        self.assertEqual(scalar(slot, "is_character_slot"), "Deputy_Leader")
        self.assertEqual(scalar(slot, "is_hired_as_advisor"), "yes")
        guard = one(vacate, "if")
        self.assertEqual(scalar(one(guard, "limit"), "has_idea"), person + "_Deputy")
        self.assertEqual(scalar(guard, "deactivate_advisor"), person + "_Deputy")
        self.assertEqual(scalar(one(promote, "promote_character"), "character"), person)
        self.assertEqual(scalar(one(one(branch, "else"), "add_country_leader_role"), "character"), person)

    def test_rotation_rechecks_government_and_original_incumbent(self):
        d = named("common/decisions/DHGE_eng_v12_decisions.txt", "DHGE_ENG_dec_swap_beaverbrook_attlee")
        t = {n.key: n for n in parse_file(MOD / "common/scripted_triggers/DHGE_v660a_ministers.txt")}
        can = "DHGE_ENG_can_rotate_armaments"
        live = "DHGE_ENG_war_cabinet_in_office"
        valid = "DHGE_ENG_rotation_still_valid"
        self.assertEqual(scalar(one(one(d, "available"), "custom_trigger_tooltip"), can), "yes")
        self.assertEqual(scalar(t[can], live), "yes")
        self.assertEqual(scalar(t[live], "has_government"), "democratic")
        self.assertEqual(scalar(t[live], "has_war"), "yes")
        self.assertEqual(scalar(one(t[live], "ENG_Winston_Churchill"), "is_country_leader"), "yes")
        self.assertEqual(scalar(t[valid], can), "yes")
        self.assertEqual(scalar(one(d, "cancel_trigger"), valid), "no")
        remove = one(one(d, "remove_effect"), "hidden_effect")
        swap = one(remove, "if")
        self.assertEqual(scalar(one(swap, "limit"), valid), "yes")
        self.assertEqual(scalar(d, "days_remove"), "14")
        self.assertEqual(scalar(d, "cost"), "20")
        for refund in [one(one(d, "cancel_effect"), "if"), one(remove, "else_if")]:
            self.assertEqual(scalar(one(refund, "limit"), "DHGE_ENG_rotation_pending"), "yes")
            self.assertEqual(scalar(refund, "add_political_power"), scalar(d, "cost"))
        start = one(one(d, "complete_effect"), "hidden_effect")
        markers = {scalar(n, "has_idea"): scalar(n, "has_country_flag")
                   for n in children_of(one(t[valid], "OR"))}
        self.assertEqual(len(markers), 2)
        a, b = "ENG_Clement_Attlee_AM", "ENG_Lord_Beaverbrook_AM"
        for current, target, step in [(a, b, "if"), (b, a, "else_if")]:
            self.assertEqual(scalar(one(t[can], current[:-3]), "is_character_slot"), "Armaments_Minister")
            self.assertEqual(scalar(one(one(start, step), "limit"), "has_idea"), current)
            self.assertEqual(scalar(one(start, step), "set_country_flag"), markers[current])
            action = one(swap, step)
            self.assertEqual(scalar(one(action, "limit"), "has_idea"), current)
            self.assertEqual(scalar(action, "deactivate_advisor"), current)
            self.assertEqual(scalar(action, "activate_advisor"), target)
        for finish in [remove, one(one(d, "cancel_effect"), "if")]:
            self.assertEqual({n.value for n in get_nodes(children_of(finish), "clr_country_flag")},
                             set(markers.values()))

    def test_herriot_dynamic_portrait_matches_registered_character(self):
        key = "DHGE_FRA_Edouard_Herriot"
        startup = parse_file(MOD / "common/on_actions/DHGE_v3_startup_split_on_actions.txt")
        generated, = (n for n in walk_nodes(startup) if n.key == "generate_character" and scalar(n, "name") == key)
        original = named("common/characters/DHGE_fra_v12_characters.txt", key)
        for kind in ("civilian", "army"):
            portrait = one(one(generated, "portraits"), kind)
            self.assertEqual(scalar(portrait, "large"), "GFX_portrait_" + key)
            for size in ("large", "small"):
                self.assertEqual(scalar(portrait, size), scalar(one(one(original, "portraits"), kind), size))
        self.assertTrue((MOD / "gfx/leaders/FRA/FRA_Edouard_Herriot.png").is_file())
