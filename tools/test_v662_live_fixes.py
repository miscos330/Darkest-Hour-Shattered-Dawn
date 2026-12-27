"""Faults seen in the live test of 2026-12-27: civil war events told twice, and a cartoon behind the console."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import sys
import unittest

REPO = Path(os.environ.get("DHGE_REPO") or Path(__file__).resolve().parent.parent)
MOD = Path(os.environ.get("DHGE_MOD") or REPO / "mod")
sys.path[:0] = [str(REPO), str(REPO / "tools")]

from tools.dhge_start_gate import parse  # noqa: E402

EVENTS = "events/DHGE_v510_2acw_events.txt"
FOCUSES = [f"common/national_focus/DHGE_{tag}_focus.txt" for tag in ("csa", "psa", "nen", "tex")]
ONCE = {f"DHGE_v510_2acw.{n}": f"DHGE_v510_2acw_{n}_fired" for n in (2, 3, 4, 7, 8, 10, 12, 14, 19, 20)}
VICTORY = {f"DHGE_v510_2acw.{n}": f"DHGE_v510_2acw_{tag}_victory" for n, tag in
           ((21, "csa"), (22, "psa"), (23, "nen"), (24, "tex"))}
# Another border patrol or arms convoy is news again.
REPEATS = {"DHGE_v510_2acw.13", "DHGE_v510_2acw.15"}


def read(rel: str):
    return parse((MOD / rel).read_text(encoding="utf-8-sig"))


def blocks(nodes):
    for node in nodes:
        if isinstance(node.value, tuple):
            yield node
            yield from blocks(node.value)


def leaves(nodes, path=()):
    for node in nodes:
        if isinstance(node.value, tuple):
            yield from leaves(node.value, (*path, node.key))
        else:
            yield (*path, node.key), node.value


def sent(nodes, guards=()):
    """(event id, 'key value' of every flag tested with limit = { NOT = { ... } } around the sender)."""
    for node in nodes:
        if node.key == "country_event":
            yield next(x.value for x in node.value if x.key == "id"), guards
        elif isinstance(node.value, tuple):
            own = tuple(f"{path[-1]} {value}" for path, value in leaves(node.value) if path[:2] == ("limit", "NOT"))
            yield from sent(node.value, (*guards, *own) if node.key == "if" else guards)


class CivilWarToldOnce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = {next(x.value for x in n.value if x.key == "id"): n.value
                      for n in read(EVENTS) if n.key == "country_event"}
        senders = [event for body in cls.events.values() for event, _ in sent(body)]
        senders += [event for rel in FOCUSES for event, _ in sent(read(rel))]
        cls.repeated = {e for e in senders if senders.count(e) > 1 and e.startswith("DHGE_v510_2acw.")}

    def test_events_close_themselves(self):
        for event, flag in ONCE.items():
            with self.subTest(event):
                facts = set(leaves(self.events[event]))
                self.assertIn((("trigger", "NOT", "has_country_flag"), flag), facts)
                self.assertIn((("immediate", "set_country_flag"), flag), facts)

    def test_focuses_promise_only_what_comes(self):
        seen = set()
        for rel in FOCUSES:
            for event, guards in sent(read(rel)):
                if event not in {*ONCE, *VICTORY}:
                    continue
                seen.add(event)
                with self.subTest(f"{rel} {event}"):
                    want = f"has_country_flag {ONCE[event]}" if event in ONCE else f"has_global_flag {VICTORY[event]}"
                    self.assertIn(want, guards)
        self.assertEqual(seen, {*ONCE, *VICTORY})

    def test_rewards_stay_when_the_event_has_come(self):
        """What a focus gives instead: the political power of the victory, or the end of the Long crisis."""
        instead = {}
        for rel in FOCUSES:
            for node in blocks(read(rel)):
                for sender, other in zip(node.value, node.value[1:]):
                    if sender.key == "if" and other.key == "else":
                        for event, _ in sent((sender,)):
                            instead.setdefault(event, []).append(set(leaves(other.value)))
        for event, count in zip(VICTORY, (2, 2, 2, 3)):
            self.assertEqual(instead[event], [{(("add_political_power",), "150")}] * count, event)
        [kingfish] = instead["DHGE_v510_2acw.3"]
        legacy = "DHGE_v510_csa_kingfish_legacy"
        self.assertEqual(kingfish, {
            (("add_power_balance_value", "id"), "DHGE_bop_CSA"), (("add_power_balance_value", "value"), "-0.25"),
            (("if", "limit", "NOT", "has_idea"), legacy), (("if", "add_ideas"), legacy), (("add_stability",), "0.05")})

    def test_the_union_breaks_apart_once(self):
        """The openings are told once, so a second outbreak would leave the new states without theirs."""
        focus = next(n.value for n in read("common/national_focus/DHGE_v360_four_majors_focus.txt")
                     if ("id", "DHGE_V360_USA_acw2_1") in {(x.key, x.value) for x in n.value})
        self.assertEqual(list(sent(focus)), [(
            "DHGE_v360_maj.2", ("has_global_flag DHGE_v360_2acw_resolved", "has_country_flag DHGE_rt_USA_active"))])

    def test_every_repeated_sender_is_known(self):
        # The openings also come from the outbreak itself, in two other files.
        openings = {f"DHGE_v510_2acw.{n}" for n in (2, 7, 10, 12)}
        self.assertEqual(self.repeated | openings, {*ONCE, *VICTORY, *REPEATS})


class ConsoleAndTexts(unittest.TestCase):
    def test_console_panel_is_ours(self):
        data = (MOD / "gfx/interface/console_win_bg.dds").read_bytes()
        self.assertEqual((int.from_bytes(data[16:20], "little"), int.from_bytes(data[12:16], "little")), (500, 412))
        lock = (REPO / "baseline/assets_base_lock.json").read_text(encoding="utf-8")
        self.assertNotIn(hashlib.sha256(data).hexdigest(), lock)

    def test_every_doctrine_category_has_an_icon(self):
        # The engine asks for this name whenever a tooltip lists a bonus for the category.
        text = (MOD / "interface/DHGE_v610_ui_and_icon_fixes.gfx").read_text(encoding="utf-8")
        pictures = {"militia": "unit_militia", "carrier_fighter": "unit_air_cv_fighter", "carrier_cas": "unit_air_cv_cas",
                    "carrier_nav_bomber": "unit_air_cv_nav_bomber", "scout_plane": "unit_air_scout_plane",
                    "maritime_patrol_bomber": "unit_air_maritime_patrol_plane"}
        for name, picture in pictures.items():
            icons = [s for s in text.split("spriteType") if f'"GFX_unit_category_{name}_icon_small"' in s]
            self.assertEqual(len(icons), 1, name)
            self.assertIn(f'"gfx/texticons/Text_Texticons/{picture}_icon_small.dds"', icons[0])
            # Every picture holds two frames side by side.
            self.assertIn("noOfFrames = 2", icons[0])
        for language, name in (("simp_chinese", "民兵"), ("english", "Militia")):
            names = (MOD / f"localisation/{language}/DHGE_v662_names_l_{language}.yml").read_text(encoding="utf-8-sig")
            self.assertIn(f' category_militia: "{name}"', names.splitlines())

    def test_no_route_text_ends_in_a_lone_full_stop(self):
        # Sixteen characters fit on a line; 33 left a lone full stop on the third.
        text = (MOD / "localisation/simp_chinese/DHGE_rt_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        first = {k: v.split("\\n")[0] for k, v in re.findall(r'^ (DHGE_rt_\w+_cat_desc):\d* "(.*)"$', text, re.M)}
        self.assertGreater(len(first), 5)
        self.assertEqual({k: len(v) for k, v in first.items() if len(v) % 16 == 1}, {})


if __name__ == "__main__":
    unittest.main()
