"""What the user decided on 26 December 2026: the powers are asked about the American civil war, and two Spanish routes keep their names."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"
STARTS = ("events/DHGE_v360_four_majors_events.txt", "common/scripted_effects/DHGE_rt_prep_effects.txt")
ASKED = "DHGE_v510_2acw_powers_asked"
CARDS = "common/scripted_localisation/DHGE_redux_ui_loc.txt"


def read(rel: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"#[^\n]*", "", (MOD / rel).read_text(encoding="utf-8-sig")))


class AmericanCivilWar(unittest.TestCase):
    def test_three_powers_are_asked_once_wherever_the_war_starts(self):
        ask = "".join(f" if = {{ limit = {{ country_exists = {tag} }} {tag} = {{ country_event = {{ id = DHGE_v510_2acw.18 days = 21 }} }} }}"
                      for tag in ("ENG", "GER", "JAP"))
        block = f"if = {{ limit = {{ NOT = {{ has_global_flag = {ASKED} }} }} set_global_flag = {ASKED}{ask} }}"
        for rel in STARTS:
            text = read(rel)
            with self.subTest(rel):
                self.assertEqual(text.count("id = DHGE_v510_2acw.17 "), 1)
                self.assertEqual(text.count(block), 1)
                self.assertEqual(text.count("DHGE_v510_2acw.18"), 3)

    def test_every_start_of_the_war_asks_them(self):
        """Mexico's event marks a start; no other script may have one without the question."""
        found = {p.relative_to(MOD).as_posix() for folder in ("common", "events") for p in (MOD / folder).rglob("*.txt")
                 if re.search(r"id = DHGE_v510_2acw\.17 days", p.read_text(encoding="utf-8-sig", errors="replace"))}
        self.assertEqual(found, set(STARTS))


class SpanishRouteNames(unittest.TestCase):
    ROUTES = {"FAL": ("DHGE_SPA_falange_active", "DHGE_SPA_falange_syndicalism"),
              "POU": ("DHGE_SPA_poum_active", "DHGE_SPA_poum_revolution")}

    def test_the_route_is_named_before_the_side_it_belongs_to(self):
        text = read(CARDS)
        for key, (flag, focus) in self.ROUTES.items():
            side = {"FAL": "DHGE_SPA_nationalist_victory", "POU": "DHGE_SPA_republican_victory"}[key]
            # Burgos leads the Falange: a country made by script, for which only original_tag = SPA holds.
            for tag in ("", "original_tag = SPA " if key == "FAL" else "tag = SPA "):
                with self.subTest(key, tag=tag):
                    row = (f'text = {{ trigger = {{ {tag}OR = {{ has_country_flag = {flag} has_completed_focus = {focus} }} }} '
                           f'localization_key = "DHGE_MP_SPA_{key}" }}')
                    self.assertEqual(text.count(row), 1)
                    self.assertLess(text.index(row), text.index(f"trigger = {{ {tag.replace('original_', '')}OR = {{ has_country_flag = {side}"))

    def test_the_focuses_exist(self):
        tree = read("common/national_focus/DHGE_spa_focus.txt")
        for _flag, focus in self.ROUTES.values():
            self.assertEqual(tree.count(f"id = {focus} "), 1)


if __name__ == "__main__":
    unittest.main()
