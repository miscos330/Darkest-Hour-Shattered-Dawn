"""The 1933 briefing must follow the decisions it advertises."""
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"


def read(rel):
    return (MOD / rel).read_text(encoding="utf-8-sig")


class StartupBriefing(unittest.TestCase):
    def test_weimar_budget_and_deadline(self):
        family = read("common/decisions/DHGE_rt_decisions.txt").split("DHGE_rt_GER_red_cat =")[0]
        prices = [int(n) for n in re.findall(r"^\s*cost = (\d+)$", family, re.M)]
        self.assertEqual((prices[0], sum(prices[1:])), (25, 55))
        self.assertIn("days_mission_timeout = 90", family)
        self.assertIn("date < 1934.1.1", family)
        triggers = read("common/scripted_triggers/DHGE_rt_triggers.txt")
        for threshold in (39, 69):
            self.assertIn(f"DHGE_wei_coalition_support > {threshold}", triggers)
        for lang in ("simp_chinese", "english"):
            text = read(f"localisation/{lang}/DHGE_startup_l_{lang}.yml")
            caption = re.search(r'^ DHGE_SW_GER_COALITION:0 "(.+)"$', text, re.M).group(1)
            for num in ("1934", "25", "55", "90", "40", "69", "70"):
                self.assertIn(num, caption)
            self.assertNotIn("先推进国策；想换路线", text)
            self.assertNotIn("Work the focus tree; to switch paths", text)

    def test_briefing_dispatch_and_control_bindings(self):
        loc = read("common/scripted_localisation/DHGE_startup_loc.txt")
        body = loc.split("name = DHGE_GetStartupBriefing")[1]
        # Special starts and locked/started paths must precede the general opening advice.
        default = body.index('"DHGE_SW_BRIEF_GER"')
        for key in ("ACT2_BRIEF_GER", "BRIEF_GER_PROGRESS", "BRIEF_GER_LATE", "BRIEF_GER_LEGACY", "BRIEF_GER_VOTE"):
            self.assertLess(body.index(f'"DHGE_SW_{key}"'), default)
        self.assertIn("has_completed_focus = GER_Chancellor_Hitler", body[:default])
        subtitle = loc.split("name = DHGE_GetStartupSubtitle")[1].split("defined_text")[0]
        self.assertIn("DHGE_rt_four_stage = yes", subtitle)
        self.assertIn("NOT = { has_completed_focus = GER_Enabling_Act }", subtitle)
        gui = read("interface/DHGE_startup_ui.gui")
        self.assertNotIn("GFX_DHGE_d_treaty_document", gui)
        for name in ("DHGE_GetStartupPosters", "DHGE_GetStartupAutomation", "DHGE_GetStartupBriefing"):
            self.assertIn(f"[This.{name}]", gui)
            self.assertIn(f"name = {name}", loc)


if __name__ == "__main__":
    unittest.main()
