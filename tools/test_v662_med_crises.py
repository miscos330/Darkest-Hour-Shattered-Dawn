"""The first stage of two crises does not run again beside the second.

The engine starts a mission again about two weeks after it ends for as long as its activation holds, so a first stage
that has timed out must close itself.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest

REPO = Path(os.environ.get("DHGE_REPO") or Path(__file__).resolve().parent.parent)
MOD = Path(os.environ.get("DHGE_MOD") or REPO / "mod")
sys.path[:0] = [str(REPO), str(REPO / "tools")]

from tools.dhge_start_gate import parse  # noqa: E402

MED = "common/decisions/DHGE_v3_med_decisions.txt"
MED_ACTIONS = "common/on_actions/DHGE_v3_med_on_actions.txt"
MED_EFFECTS = "common/scripted_effects/DHGE_med_effects.txt"
OUTBREAK = "events/SPA_events.txt"
S38 = (1938, 9, 28)
S33 = (1933, 1, 1)
CRISES = (("DHGE_v3_ita_crisis_abyssinia_s1", "DHGE_v3_ita_crisis_abyssinia_s2", "DHGE_ITA_v3_abyssinia_act_unlocked",
           "DHGE_ITA_v3_abyssinia_s2_active", "DHGE_ITA_v3_abyssinia_resolved", "DHGE_ITA_v3_abyssinia_resolved"),
          ("DHGE_v3_spa_crisis_mutiny_s1", "DHGE_v3_spa_crisis_mutiny_s2", "DHGE_SPA_v3_mutiny_countdown_started",
           "DHGE_SPA_v3_mutiny_s2_active", "DHGE_SPA_v3_civil_war_settled", "DHGE_SPA_v3_siege_prolonged"))
WAR = "has_global_flag Spanish_Civil_War"
FIGHTING = "any_enemy_country original_tag SPA"


def read(rel: str):
    return parse((MOD / rel).read_text(encoding="utf-8-sig"))


def blocks(nodes):
    for node in nodes:
        if isinstance(node.value, tuple):
            yield node
            yield from blocks(node.value)


def blocks_and_leaves(nodes):
    for node in nodes:
        yield node
        if isinstance(node.value, tuple):
            yield from blocks_and_leaves(node.value)


def part(nodes, key):
    return next((n.value for n in nodes if n.key == key), ())


def met(nodes, start, facts: set[str], scope="") -> bool:
    """All triggers hold. A plain trigger holds when 'key value' is listed."""
    def one(n):
        if n.key == "OR":
            return any(met((x,), start, facts, scope) for x in n.value)
        if n.key == "NOT":
            return not any(met((x,), start, facts, scope) for x in n.value)
        if n.key == "DHGE_start_1938":
            return (start == S38) == (n.value == "yes")
        if n.key == "has_start_date":
            day = tuple(map(int, n.value.split(".")))
            return start > day if n.op == ">" else start < day
        if isinstance(n.value, tuple):
            return met(n.value, start, facts, f"{scope}{n.key} ")
        return f"{scope}{n.key} {n.value}" in facts
    return all([one(n) for n in nodes])


class MedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.med = {n.key: n.value for n in blocks(read(MED))}
        cls.effects = {n.key: n.value for n in read(MED_EFFECTS)}


class TwoStageCrises(MedCase):
    def test_stage_one_closes_when_stage_two_begins(self):
        for first, second, begun, stage_two, settled, overrun in CRISES:
            with self.subTest(first):
                def runs(mission, *flags):
                    facts = {"ETH exists yes", WAR, *(f"has_country_flag {f}" for f in flags)}
                    return met(part(self.med[mission], "activation"), S33, facts)
                timeout = [x for n in part(self.med[first], "timeout_effect") for x in self.effects.get(n.key, (n,))]
                written = {n.value for n in timeout if n.key == "set_country_flag"}
                self.assertEqual(written, {stage_two})
                self.assertTrue(runs(first, begun))
                self.assertFalse(runs(first, begun, stage_two))
                self.assertTrue(runs(second, begun, stage_two))
                for mission in (first, second):
                    self.assertFalse(runs(mission, begun, stage_two, settled))
                self.assertFalse(runs(second, begun, stage_two, overrun))
                for effect, closing in (("complete_effect", settled), ("timeout_effect", overrun)):
                    self.assertIn(closing, {n.value for n in part(self.med[second], effect)})


class SpanishWar(MedCase):
    """The crisis of 1933 waits for the war of 1936, and the hunger years wait for its end."""

    S2, S3 = "DHGE_v3_spa_crisis_mutiny_s2", "DHGE_v3_spa_crisis_postwar_ruin"
    PEACE = {"DHGE_SPA_v3_civil_war_settled", "DHGE_SPA_v3_postwar_unlocked"}

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        monthly = part(part(read(MED_ACTIONS), "on_actions"), "on_monthly")
        cls.told = {event: n.value for n in blocks(monthly) if n.key == "if"
                    for event in (part(b.value, "id") for b in n.value if b.key == "country_event")}

    def runs(self, mission, start, *facts):
        return met(part(self.med[mission], "activation"), start, {"check_variable DHGE_spa_ruin 25", *facts})

    def test_second_stage_waits_for_the_war(self):
        begun = "has_country_flag DHGE_SPA_v3_mutiny_s2_active"
        self.assertFalse(self.runs(self.S2, S33, begun))
        self.assertTrue(self.runs(self.S2, S33, begun, WAR))
        self.assertIn(("has_war", "no"), {(n.key, n.value) for n in part(self.med[self.S2], "available")})

    def test_the_outbreak_ends_the_countdown_and_tells_the_rising(self):
        outbreak = next(n.value for n in blocks(read(OUTBREAK))
                        if part(n.value, "id") == "SPA_Civil_War_Outbreak.1" and part(n.value, "immediate"))
        lines = [(n.key, n.value) for n in blocks_and_leaves(part(outbreak, "immediate"))]
        self.assertEqual(lines.count(("DHGE_SPA_v3_rising_effect", "yes")), 1)
        self.assertLess(next(i for i, (key, _) in enumerate(lines) if key == "declare_war_on"),
                        lines.index(("DHGE_SPA_v3_rising_effect", "yes")))
        running, tell = self.effects["DHGE_SPA_v3_rising_effect"]
        begun, late, settled = (f"has_country_flag DHGE_SPA_v3_{f}" for f in
                                ("mutiny_countdown_started", "mutiny_s2_active", "civil_war_settled"))
        self.assertTrue(met(part(running.value, "limit"), S33, {begun}))
        self.assertFalse(met(part(running.value, "limit"), S33, {begun, late}))
        self.assertIn(("remove_mission", "DHGE_v3_spa_crisis_mutiny_s1"), {(n.key, n.value) for n in running.value})
        self.assertIn(("DHGE_SPA_v3_mutiny_unstoppable_effect", "yes"), {(n.key, n.value) for n in running.value})
        self.assertTrue(met(part(tell.value, "limit"), S33, {begun, late}))
        self.assertEqual(part(part(tell.value, "country_event"), "id"), "DHGE_v3_med_ev.89")
        for step in (running, tell):
            self.assertFalse(met(part(step.value, "limit"), S33, set()))
            self.assertFalse(met(part(step.value, "limit"), S33, {begun, late, settled}))

    def test_the_nationalists_take_over_the_board(self):
        """A country born of a civil war has no variables of its own."""
        outbreak = next(n.value for n in blocks(read(OUTBREAK))
                        if part(n.value, "id") == "SPA_Civil_War_Outbreak.1" and part(n.value, "immediate"))
        steps = [(who.key, n.key) for who in blocks(part(outbreak, "immediate")) if who.key in ("SPA", "SPN")
                 for n in who.value]
        share = ("SPN", "DHGE_SPA_v3_share_board_effect")
        self.assertEqual(steps.count(share), 1)
        # After the rising, which adds the ruins of its first days
        self.assertLess(steps.index(("SPA", "DHGE_SPA_v3_rising_effect")), steps.index(share))
        taken = {v.key: v.value for n in self.effects["DHGE_SPA_v3_share_board_effect"] for v in n.value}
        board = {"ruin", "polar", *(f"prov_{x}" for x in ("mad", "cat", "and", "cas", "vas", "ast"))}
        self.assertEqual(taken, {f"DHGE_spa_{x}": f"SPA.DHGE_spa_{x}" for x in board})

    def test_the_board_of_a_nationalist_player_is_refreshed(self):
        """on_weekly_SPA is for the Republic's tag; the Nationalists get a tag of their own at the outbreak."""
        actions = part(read("common/on_actions/DHGE_v220_qol_on_actions.txt"), "on_actions")
        player = part(part(part(actions, "on_weekly"), "effect"), "if")
        self.assertEqual([(n.key, n.value) for n in part(player, "limit")], [("is_ai", "no")])
        refresh = next(n.value for n in blocks(player) if n.key == "if" and part(n.value, "add_to_variable"))
        self.assertEqual([n.key for n in part(refresh, "add_to_variable")], ["DHGE_v3_spa_board_dirty"])
        self.assertTrue(met(part(refresh, "limit"), S33, {"original_tag SPA", "tag D01"}))
        self.assertFalse(met(part(refresh, "limit"), S33, {"original_tag SPA", "tag SPA"}))
        self.assertFalse(met(part(refresh, "limit"), S33, {"original_tag POR", "tag POR"}))

    def test_the_nationalist_victors_face_the_hunger_years(self):
        victory = next(n.value for n in blocks(read(OUTBREAK)) if part(n.value, "id") == "SPN_PostWar.1")
        floor = next(n.value for n in blocks(victory) if n.key == "if" and part(n.value, "set_variable"))
        ruins = int(part(part(floor, "set_variable"), "DHGE_spa_ruin"))
        self.assertTrue(met(part(floor, "limit"), S33, {f"check_variable DHGE_spa_ruin {ruins}"}))
        self.assertFalse(met(part(floor, "limit"), S38, {f"check_variable DHGE_spa_ruin {ruins}"}))
        mission = {n.key: n for n in blocks(self.med[self.S3]) if n.key in ("activation", "available")}
        starts, ends = (int(part(part(mission[k].value, "check_variable"), "DHGE_spa_ruin"))
                        for k in ("activation", "available"))
        # The focus on the aftermath takes five points off before the board of the hunger years opens.
        self.assertGreater(ruins - 5, starts)
        # The rebuilding button takes twelve off at once and again after 90, 180 and 270 of the 365 days.
        self.assertLess(ruins - 5 - 4 * 12, ends)

    def test_a_deadline_passed_in_the_war_does_not_end_it(self):
        flags = {n.value for n in blocks_and_leaves(part(self.med[self.S2], "timeout_effect")) if n.key == "set_country_flag"}
        self.assertFalse(flags & self.PEACE)

    def test_hunger_years_need_a_finished_war(self):
        unlocked = "has_country_flag DHGE_SPA_v3_postwar_unlocked"
        for start in (S33, S38):
            self.assertFalse(self.runs(self.S3, start, unlocked))
            self.assertFalse(self.runs(self.S3, start, unlocked, WAR, FIGHTING))
            self.assertTrue(self.runs(self.S3, start, unlocked, WAR))

    def test_the_peace_after_a_long_war_is_told_once(self):
        legacy = part(self.told["DHGE_v3_med_ev.96"], "limit")
        overrun = "has_country_flag DHGE_SPA_v3_siege_prolonged"
        self.assertFalse(met(legacy, S33, {overrun, FIGHTING}))
        self.assertTrue(met(legacy, S33, {overrun}))
        # A focus or decision may have opened the next act in the days before.
        self.assertTrue(met(legacy, S33, {overrun, *(f"has_country_flag {f}" for f in self.PEACE)}))
        # It stands first, because it closes the block that tells the peace of 1939.
        self.assertLess(list(self.told).index("DHGE_v3_med_ev.96"), list(self.told).index("DHGE_v3_med_ev.135"))
        written = {(n.key, n.value) for n in self.told["DHGE_v3_med_ev.96"] if n.key.endswith("country_flag")}
        self.assertEqual(written, {("clr_country_flag", "DHGE_SPA_v3_siege_prolonged"), *(("set_country_flag", f) for f in self.PEACE)})
        self.assertFalse(met(part(self.told["DHGE_v3_med_ev.135"], "limit"), S33, set()))
        drift = next(n.value for n in blocks(read(MED_ACTIONS)) if n.key == "if"
                     and any(x.key == "add_to_variable" and part(x.value, "DHGE_spa_polar") for x in n.value))
        self.assertIn("Spanish_Civil_War", str(part(drift, "limit")))


if __name__ == "__main__":
    unittest.main()
