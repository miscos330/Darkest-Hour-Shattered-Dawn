"""State-view templates instantiated by the engine, including strategic locations."""
from pathlib import Path
import unittest

from tools._paths import resolve_hoi4_game_dir, skip_unless_assets
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file


GUI = Path("interface/countrystateview.gui")
MOD = Path(__file__).resolve().parents[1] / "mod"


def declarations(root):
    gui, = get_nodes(parse_file(root / GUI), "guiTypes")
    return children_of(gui)


class StateView(unittest.TestCase):
    def test_strategic_location_entry(self):
        def named(nodes, kind, name):
            matches = [n for n in get_nodes(nodes, kind) if first_scalar(children_of(n), "name") == name]
            self.assertEqual(len(matches), 1, name)
            return children_of(matches[0])

        top = declarations(MOD)
        state = named(top, "containerWindowType", "countrystateview")
        province = named(state, "containerWindowType", "province_info_window")
        named(province, "gridBoxType", "strategic_locations_grid")
        entry = named(top, "containerWindowType", "province_view_strategic_location_entry")
        icon = named(entry, "iconType", "icon")
        self.assertEqual(first_scalar(icon, "quadTextureSprite"), "GFX_idea_unknown")
        self.assertEqual(first_scalar(icon, "scale"), "0.8")

    @skip_unless_assets(game=True)
    def test_native_top_level_declarations(self):
        def keys(root):
            return {(n.key, first_scalar(children_of(n), "name")) for n in declarations(root)}

        self.assertFalse(keys(resolve_hoi4_game_dir()) - keys(MOD))
