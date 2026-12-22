"""The special-forces folder must stay DLC-gated, visible and reachable in the normal doctrine flow."""
from pathlib import Path
import struct
import unittest

from tools._paths import resolve_hoi4_game_dir, skip_unless_assets
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, strip_quotes

MOD = Path(__file__).resolve().parents[1] / "mod"
FOLDERS = "common/doctrines/folders/doctrine_folders.txt"
GRAND = "common/doctrines/grand_doctrines/special_forces_grand_doctrines.txt"
GUI = "interface/doctrines/doctrines_view.gui"


def one(node, key):
    hit, = get_nodes(children_of(node), key)
    return hit


def named(parent, key, name):
    hit, = (n for n in get_nodes(children_of(parent), key) if first_scalar(children_of(n), "name") == name)
    return hit


def controls(root):
    gui, = parse_file(root / GUI)
    view = named(gui, "containerWindowType", "country_doctrine_view")
    tab = named(gui, "containerWindowType", "doctrine_folder_tab")
    return (named(view, "gridBoxType", "folders_grid"), named(tab, "buttonType", "folder_button"),
            named(view, "buttonType", "close_button"))


class SpecialForces(unittest.TestCase):
    def test_dlc_and_specialization(self):
        folders = parse_file(MOD / FOLDERS)
        self.assertEqual([item.key for item in folders], ["land", "naval", "air", "special_forces"])
        choice = one(one(folders[-1], "allowed"), "OR")
        self.assertCountEqual([(n.key, strip_quotes(n.value)) for n in children_of(choice)],
                              [("has_dlc", "No Compromise, No Surrender"), ("has_dlc", "Arms Against Tyranny")])
        techs = {n.key for block in parse_file(MOD / "common/technologies/LAND_Special_Forces.txt")
                 for n in children_of(block)}
        primary, secondary = parse_file(MOD / "common/doctrines/tracks/special_forces_tracks.txt")
        self.assertFalse(get_nodes(children_of(primary), "active"))
        self.assertEqual(one(one(secondary, "active"), "can_unlock_second_track_of_sf_doctrine").value, "yes")
        branches = parse_file(MOD / GRAND)
        self.assertCountEqual([b.key for b in branches], ["special_forces_quantity", "special_forces_quality"])
        for branch in branches:
            self.assertEqual(one(branch, "folder").value, "special_forces")
            self.assertEqual(one(branch, "xp_type").value, "army")
            self.assertEqual(one(branch, "xp_cost").value, "60")
            gate, = children_of(one(branch, "available"))
            self.assertEqual(gate.key, "OR")
            self.assertCountEqual([(n.key, n.value) for n in children_of(gate)],
                                  [("has_tech", x) for x in ("Mountain_Warfare", "Naval_Landing_Forces", "Static_Line")])
            self.assertTrue(all(n.value in techs for n in children_of(gate)))
            self.assertEqual([n.key for n in children_of(one(branch, "tracks"))], [primary.key, secondary.key])

    def test_fourth_tab_capacity(self):
        grid, _, _ = controls(MOD)
        self.assertEqual(one(grid, "max_slots_vertical").value, "1")
        self.assertFalse(get_nodes(children_of(grid), "max_slots_horizontal"))

    @skip_unless_assets(game=True)
    def test_native_tab_and_small_screen(self):
        game = resolve_hoi4_game_dir()
        grid, button, close = controls(MOD)
        native, _, _ = controls(game)
        for key in ("position", "slotsize"):
            self.assertEqual([(n.key, n.value) for n in children_of(one(grid, key))],
                             [(n.key, n.value) for n in children_of(one(native, key))])
        gfx, = parse_file(MOD / "interface/countrytechtreeview.gfx")
        sprite = named(gfx, "spriteType", strip_quotes(one(button, "quadTextureSprite").value))
        path = strip_quotes(one(sprite, "textureFile").value)
        texture = next(base / path for base in (MOD, game) if (base / path).is_file())
        with texture.open("rb") as handle:
            width, = struct.unpack_from("<I", handle.read(20), 16)
        slot = int(one(one(grid, "slotsize"), "width").value)
        right = int(one(one(grid, "position"), "x").value) + (len(parse_file(MOD / FOLDERS)) - 1) * slot
        right += int(one(one(button, "position"), "x").value) + width // int(one(sprite, "noOfFrames").value)
        for logical_width in (1280, 1366, 1920 / 1.25):
            self.assertLess(right, logical_width + int(one(one(close, "position"), "x").value))
