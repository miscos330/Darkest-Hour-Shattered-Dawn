"""Check the player-facing settlements and their independent free/automatic counterparts."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm
from pdx_parser import children_of, first_scalar, get_nodes, walk_nodes


def fields(node, key):
    return [n.value for n in walk_nodes(children_of(node)) if n.key == key and isinstance(n.value, str)]


def signature(nodes, skip_pp=False):
    return [(n.key, n.op, signature(n.value, skip_pp) if isinstance(n.value, list) else n.value)
            for n in nodes if not (skip_pp and n.key == "add_political_power")]


class Settlement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        cls.decisions = {n.key: n for _, _, n in cls.idx.decisions}

    def test_charged_endpoints_keep_non_cash_outcomes(self):
        for key, price, duration, reward in (
            ("DHGE_ARG_dec_beef_quota_negotiation", "35", "60", "add_extra_state_shared_building_slots"),
            ("DHGE_USA_lobby_capitol", "45", "45", "add_stability"),
            ("DHGE_ITA_convene_grand_council", "45", "45", "add_stability"),
            ("DHGE_v270_am_surplus_clearance", "10", "45", "add_money_with_tooltip_effect"),
            ("DHGE_chi_dec_stipend_freeze", "20", "45", "add_money_with_tooltip_effect"),
            ("DHGE_SOV_nkvd_arrest_quota", "20", None, "add_to_variable"),
            ("SPA_Mexican_Brigades", "20", None, "country_event"),
            ("SPA_Second_Mexican_Brigades", "20", None, "country_event"),
        ):
            with self.subTest(key=key):
                d = self.decisions[key]
                self.assertEqual(first_scalar(children_of(d), "cost"), price)
                self.assertEqual(first_scalar(children_of(d), "days_remove"), duration)
                block, = cm._v660_block(d, "remove_effect" if duration else "complete_effect")
                self.assertIn(reward, {n.key for n in walk_nodes(children_of(block))})
                self.assertEqual(fields(block, "add_political_power"), [])

    def test_free_events_and_paid_notices_differ_only_by_refund(self):
        sources = ("ita_v13.86", "nea.73", "nea.74", "prc_cw.95", "sia.30", "spa_v13.111",
                   "v360_maj.3", "v510_2acw.21", "v510_2acw.22", "v510_2acw.23", "v510_2acw.24",
                   "mil.10", "v510_2acw.1")
        for i, event in enumerate(sources, 1):
            with self.subTest(event=event):
                free = self.idx.events["DHGE_" + event][1]
                paid = self.idx.events[f"DHGE_paid_notice.{i}"][1]
                self.assertTrue(fields(free, "add_political_power"))
                self.assertFalse(fields(paid, "add_political_power"))
                self.assertEqual(signature([n for n in children_of(free) if n.key != "id"], True),
                                 signature([n for n in children_of(paid) if n.key != "id"]))
        routed = {v for n in self.decisions.values() for v in fields(n, "id")
                  if v.startswith("DHGE_paid_notice.")}
        self.assertEqual(routed, {f"DHGE_paid_notice.{i}" for i in range(1, 12)})

    def test_once_only_and_legacy_event_markers(self):
        for key, event, marker, downstream in (
            ("collab_dec_comm_beiping_tianjin", "china_collab.20", "committee_20", None),
            ("collab_dec_comm_taiyuan", "china_collab.28", "committee_28", None),
            ("mil_trigger_putsch_crisis", "mil.1", "legacy_mil", "12"),
            ("v360_dec_usa_2acw_flashpoint", "v360_maj.2", "legacy_v360_four_majors", "13"),
        ):
            flag = "DHGE_paid_" + marker
            d = self.decisions["DHGE_" + key]
            self.assertIn(flag, fields(d, "set_country_flag"))
            self.assertIn("DHGE_" + event, fields(d, "id"))
            ev = self.idx.events["DHGE_" + event][1]
            after, = cm._v660_block(ev, "after")
            self.assertIn(flag, fields(after, "clr_country_flag"))
            branch, = [n for n in walk_nodes(children_of(ev)) if n.key == "if"
                       and any(flag in fields(lim, "has_country_flag") for lim in cm._v660_block(n, "limit"))]
            if downstream:
                self.assertIn("DHGE_paid_notice." + downstream, fields(branch, "id"))
            else:
                self.assertIn("10", fields(branch, "add_political_power"))
                self.assertTrue(get_nodes(children_of(cm._v660_block(branch, "limit")[0]), "NOT"))

    def test_export_options_and_diplomatic_charges(self):
        a, b = cm._v660_block(self.idx.events["DHGE_v630_hc.8"][1], "option")
        self.assertEqual([fields(n, "add_stability") for n in (a, b)], [["0.02"], ["-0.03"]])
        self.assertEqual([fields(n, "add_political_power") for n in (a, b)], [[], ["30"]])
        d = self.decisions["DHGE_EGY_dec_suez_773_negotiation"]
        self.assertIn("ENG", fields(cm._v660_block(d, "visible")[0], "country_exists"))
        self.assertFalse(fields(d, "add_political_power"))
        ev = self.idx.events["DHGE_egy_ev.41"][1]
        self.assertFalse(fields(ev, "add_political_power"))
        self.assertIn("55", fields(ev, "money_to_gain"))

    def test_operation_warning_requires_a_real_report(self):
        ger = self.idx.categories["GER_Threat_from_the_East_category"][1]
        sov, = cm._v660_block(cm._v660_block(ger, "visible")[0], "SOV")
        self.assertEqual(fields(ger, "operation_id"), ["1"])
        for key in ("has_active_war_room_operation", "has_not_launched_war_room_operation"):
            self.assertEqual(first_scalar(children_of(sov), key), "yes")
        root, = cm._v660_block(sov, "ROOT")
        self.assertEqual(fields(root, "knows_that_prev_is_planning_specific_war_room_operation"), ["yes"])
        for tag in ("HUN", "ROM"):
            flag = tag + "_Operation_Groza_Detected"
            cat = self.idx.categories[tag + "_Threat_from_the_East_category"][1]
            self.assertEqual(fields(cat, "has_country_flag"), [flag])
            for num in (1, 2):
                name = f"{tag}_Operation_Groza_Defence.{num}"
                self.assertIn(name, fields(self.decisions["GER_Inform_Romania_and_Hungary"], "id"))
                self.assertIn(flag, fields(self.idx.events[name][1], "set_country_flag"))

    def test_civilian_locks_are_cleanup_only(self):
        source = (self.idx.mod_dir / "common/scripted_effects/DHGE_auto_construction_effects.txt").read_text(encoding="utf-8-sig")
        for slot in (1, 2, 3):
            for count in (5, 10, 15):
                name = f"DHGE_ac_s{slot}_civ{count}"
                block, = cm._v660_block(self.decisions[name], "visible")
                self.assertEqual(fields(block, "always"), ["no"])
                self.assertIn("remove_decision = " + name, source)
                self.assertNotIn("activate_decision = " + name, source)
        self.assertIn("instant_build = no", source)
