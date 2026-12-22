"""Paid diplomatic actions keep their material outcomes, never the free-host PP bonus."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm
from pdx_parser import children_of, first_scalar, get_nodes, walk_nodes


class MeetingSettlement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        cls.decisions = {d.key: d for _, _, d in cls.idx.decisions}

    def test_paid_chain_rewards(self):
        targets = {
            "DHGE_v320_raid_gran_sasso", "DHGE_v320_raid_anthropoid",
            "DHGE_v320_conf_munich", "DHGE_v320_conf_vienna", "DHGE_v320_conf_mr_pact",
            "DHGE_v3_spa_aid_fra", "DHGE_v3_pol_intermarium_rom",
            "DHGE_v3_pol_intermarium_lit", "DHGE_v3_man_map_harbin_rail",
            "DHGE_v3_man_independence_showdown",
        }
        summits = {k for k in self.decisions if k.startswith("DHGE_summit_")}
        self.assertEqual(len(summits), 30)
        for key in sorted(targets | summits):
            with self.subTest(key=key):
                decision = self.decisions[key]
                self.assertGreater(int(first_scalar(children_of(decision), "cost")), 0)
                effects = [n for phase in ("complete_effect", "remove_effect")
                           for block in cm._v660_block(decision, phase) for n in children_of(block)]
                event, = get_nodes(effects, "country_event")
                # A live multilateral crisis can separately reward all participants on a stage change.
                direct, _ = cm._pp_self_flow(self.idx, [event], frozenset())
                self.assertLessEqual(direct, 0)
                total, _ = cm._pp_self_flow(self.idx, effects, frozenset())
                self.assertLessEqual(total, int(first_scalar(children_of(decision), "cost")))

    def test_manual_vs_automatic_conferences(self):
        auto = (cm.PROJECT_ROOT / "mod/common/on_actions/DHGE_v270_conf_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("DHGE_paid_conf_", auto)
        meetings = [d for k, d in self.decisions.items() if k.startswith("DHGE_v270_dec_conf_")]
        self.assertEqual(len(meetings), 12)
        seen = set()
        for d in meetings:
            with self.subTest(key=d.key):
                block, = cm._v660_block(d, "complete_effect")
                kids = children_of(block)
                dispatch, = get_nodes(kids, "country_event")
                eid = first_scalar(children_of(dispatch), "id")
                flag = first_scalar(kids, "set_country_flag")
                self.assertEqual(flag, "DHGE_paid_conf_" + eid.split(".")[1])
                self.assertNotIn(flag, seen)
                seen.add(flag)
                self.assertIn("id = " + eid + " ", auto)
                self.assertLess(get_nodes(kids, "set_country_flag")[0].line, dispatch.line)
                host = children_of(self.idx.events[eid][1])
                self.assertEqual(first_scalar(host, "fire_only_once"), "yes")
                after, = get_nodes(host, "after")
                self.assertEqual(first_scalar(children_of(after), "clr_country_flag"), flag)
                a, b = get_nodes(host, "option")
                for opt, free in ((a, [35, 15]), (b, [20])):
                    option = children_of(opt)
                    gate, = [g for g in get_nodes(option, "if") if first_scalar(children_of(g), "add_political_power")]
                    limit, = get_nodes(children_of(gate), "limit")
                    neg, = get_nodes(children_of(limit), "NOT")
                    self.assertEqual(first_scalar(children_of(neg), "has_country_flag"), flag)
                    self.assertEqual([int(n.value) for n in walk_nodes(children_of(gate)) if n.key == "add_political_power"], free)
                    paid = [n for n in option if n is not gate]
                    self.assertEqual(cm._pp_self_flow(self.idx, paid, frozenset())[0], 0)
                    self.assertTrue(get_nodes(paid, "add_timed_idea"))
                self.assertIn("DHGE_v270_crisis_council_sync_tt", [n.value for n in walk_nodes(children_of(a)) if n.key == "custom_effect_tooltip"])

    def test_free_crisis_missions_keep_reward(self):
        for key in ("DHGE_crisis_ger_1936_rhine_test", "DHGE_crisis_ita_1936_sanctions",
                    "DHGE_crisis_spa_1936_garrisons", "DHGE_crisis_chi_1935_north_def",
                    "DHGE_crisis_ger_1938_occupation", "DHGE_v3_ita_crisis_abyssinia_s1",
                    "DHGE_v3_ita_crisis_abyssinia_s2", "DHGE_v3_pol_crisis_succession"):
            with self.subTest(key=key):
                d = self.decisions[key]
                self.assertFalse(first_scalar(children_of(d), "cost"))
                self.assertTrue(cm._v660_block(d, "activation"))
                block, = cm._v660_block(d, "complete_effect")
                self.assertGreater(cm._pp_self_flow(self.idx, children_of(block), frozenset())[0], 0)
