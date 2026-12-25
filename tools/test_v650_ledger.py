"""History ledger of the 1938 start: every flag closes what the data file says, and only that start sets them."""
from __future__ import annotations

import contextlib
import copy
import io
import operator
import sys
import tempfile
import unittest
from functools import cache
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools import build_start1938_ledger as gen  # noqa: E402
from tools.build_start1938_ledger import descend  # noqa: E402
from tools.pdx_parser import children_of, get_nodes, parse_file, read_text_lossless, walk_nodes  # noqa: E402

MOD = REPO / "mod"
EFFECTS = "common/scripted_effects/DHGE_s38_ledger_effects.txt"
SCENARIO = "common/on_actions/DHGE_00_scenario_on_actions.txt"
EFFECT = "DHGE_s38_history_ledger_effect"
STARTS = {"1933": (1933, 1, 1), "1938": (1938, 9, 28), "1946": (1946, 1, 1), "1950": (1950, 1, 1)}
OPS = {"<": operator.lt, ">": operator.gt}
DECISIONS = {"flag", "guard", "later batch", "keep"}
SETS = {"set_global_flag": "global", "set_country_flag": "country"}


@cache
def data():
    return gen.load()


@cache
def tree(rel):
    return parse_file(MOD / rel)


@cache
def flags():
    return {(e.scope, e.flag): e for e in gen.expand(data())}


@cache
def all_readers():
    return gen.readers({flag for _, flag in flags()})


def set_flags():
    """(scope, flag) pairs the effect sets, in order."""
    root, = tree(EFFECTS)
    for node, above in descend(children_of(root)):
        if node.key in SETS:
            yield ("global" if SETS[node.key] == "global" else above[0].key), node.value, above


def runs(limit, start):
    return all(OPS[n.op](STARTS[start], tuple(map(int, n.value.split("."))))
               for n in children_of(limit) if n.key == "has_start_date")


class TestData(unittest.TestCase):
    def test_all_forty_rows_are_decided(self):
        self.assertEqual([r["row"] for r in data()["rows"]], list(range(1, 41)))
        for row in data()["rows"] + data()["classes"] + data()["sweep"]:
            with self.subTest(row.get("row") or row["item"]):
                self.assertIn(row["decision"], DECISIONS)
                self.assertTrue(row["consequence"])
                if row["decision"] == "later batch":
                    self.assertIn(row["batch"], range(3, 10))

    def test_flag_rows_have_flags_and_the_reverse(self):
        named = {r for f in flags().values() for r in f.rows}
        rows = {r["row"]: r for r in data()["rows"]} | {r["id"]: r for r in data()["sweep"]}
        wanted = {k for k, r in rows.items() if "flag" in (r["decision"], r.get("also"))}
        self.assertEqual(named, wanted)

    def test_evidence_points_at_real_lines(self):
        for row in data()["rows"]:
            for ref in row["evidence"]:
                with self.subTest(row=row["row"], ref=ref):
                    rel, _, line = ref.partition(".txt")
                    path = MOD / f"{rel}.txt"
                    self.assertTrue(path.is_file())
                    if line:
                        self.assertLessEqual(int(line[1:]), len(read_text_lossless(path)[0].splitlines()))


class TestFlagsAreRead(unittest.TestCase):
    def test_data_and_readers_agree(self):
        self.assertEqual(gen.problems(list(flags().values()), all_readers()), [])

    def test_act_flags_come_with_the_flag_that_ends_the_mission(self):
        done = {(s, f) for s, f, _ in set_flags()}
        for scope, flag, partner in (
                ("POL", "DHGE_POL_v3_pilsudski_act_unlocked", "DHGE_POL_v3_succession_resolved"),
                ("ITA", "DHGE_ITA_v3_abyssinia_act_unlocked", "DHGE_ITA_v3_abyssinia_resolved"),
                ("ITA", "DHGE_ITA_v3_abyssinia_act_unlocked", "DHGE_ITA_v3_sanctions_bypassed"),
                ("IRQ", "DHGE_SKEL_irq_sidqi_fired", "DHGE_SKEL_irq_mosul_assassination_fired")):
            self.assertLessEqual({(scope, flag), (scope, partner)}, done)


class TestGenerator(unittest.TestCase):
    FLAG = "DHGE_SKEL_irq_sidqi_fired"   # one blocker and one other reader

    def problems(self, asking):
        return gen.problems([flags()["IRQ", self.FLAG]], {self.FLAG: asking})

    def test_check_reproduces_the_effect_file(self):
        # A plain run makes its own output the reference, so a family that grew or shrank shows only here.
        self.assertEqual(len(flags()), 192)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            self.assertEqual(gen._cli(["--check"]), 0, out.getvalue())
        self.assertIn("1 identical, 0 not reproduced", out.getvalue())

    def test_reader_changes_are_reported(self):
        blocker, other = all_readers()[self.FLAG]
        self.assertEqual(self.problems([blocker, other]), [])
        for asking, text in (
                ([], "nothing reads it any more"),
                ([other], "DHGE_skel.2 in"),
                ([blocker], "DHGE_skel.3 in"),
                ([blocker._replace(absent=False), other], "does not wait for"),
                ([blocker._replace(kind="global"), other], "does not wait for"),
                ([blocker, other, other._replace(object="new.1")], "new.1 in"),
        ):
            with self.subTest(text, asking=asking):
                found = self.problems(asking)
                self.assertEqual(len(found), 1, found)
                self.assertIn(text, found[0])

    def test_missions_without_the_guard_are_reported(self):
        rel, guard = "common/decisions/x.txt", "NOT = { DHGE_start_1938 = yes }"
        entry = flags()["IRQ", self.FLAG]._replace(blocks=[(rel, "old_mission"), (rel, "old_decision")])
        for activation, wanted in ((guard, 0), (f"{guard} has_war = no", 0), ("has_war = no", 1), ("", 1), ("DHGE_start_1938 = yes", 1),
                                   ("NOT = { DHGE_start_1938 = yes has_war = no }", 1), (f"OR = {{ {guard} has_war = no }}", 1)):
            with self.subTest(activation), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True)
                path.write_text(f"cat = {{ old_mission = {{ activation = {{ {activation} }} }} old_decision = {{ visible = {{ }} }} "
                                "new_mission = { activation = { has_war = no } } }", encoding="utf-8")
                self.assertEqual(len(gen.open_missions([entry], Path(tmp))), wanted)
        self.assertEqual(gen.open_missions(list(flags().values())), [])

    def test_malformed_data_is_refused(self):
        good = next(f for f in data()["flags"] if f["flag"] == self.FLAG)
        family = next(f for f in data()["flags"] if "from" in f)
        for base, change in (
                (good, {"scope": "Irq"}), (good, {"flag": "a b"}), (good, {"flag": "x_{n}"}), (good, {"note": "x"}),
                (good, {"blocks": []}), (good, {"kind": "fact"}), (good, {"blocks": ["DHGE_skel.2"]}),
                (good, {"rows": []}), (good, {"consequence": ""}), (good, {"from": 1}),
                (family, {"to": 0}), (family, {"flag": "same"})):
            with self.subTest(change), self.assertRaises(gen.LedgerError):
                gen.expand({"flags": [{**base, **change}]})
        for flags_ in ([], [good, good], [{k: v for k, v in good.items() if k != "blocks"}]):
            with self.assertRaises(gen.LedgerError):
                gen.expand({"flags": flags_})

    def test_scope_and_effect_reach_something(self):
        entry, tags = flags()["IRQ", self.FLAG], gen.country_tags()
        self.assertEqual(gen.wrong_names(EFFECT, list(flags().values()), tags), [])
        for effect, bad, text in (
                (EFFECT, entry._replace(scope="FRA"), "named after IRQ"),
                (EFFECT, entry._replace(scope="ZZZ"), "no country ZZZ"),
                (EFFECT + "_2", entry, "does not call"),
                ("", entry, "does not call")):
            with self.subTest(text, effect=effect):
                found = gen.wrong_names(effect, [bad], tags)
                self.assertEqual(len(found), 1, found)
                self.assertIn(text, found[0])

    def test_wrong_data_writes_nothing(self):
        gone, elsewhere = copy.deepcopy(data()), copy.deepcopy(data())
        entry = next(f for f in gone["flags"] if f["flag"] == self.FLAG)
        entry["blocks"] = [entry["blocks"][0].replace("DHGE_skel.2", "DHGE_skel.999")]
        next(f for f in elsewhere["flags"] if f["flag"] == self.FLAG)["scope"] = "FRA"
        before = gen.OUT.read_bytes()
        for load in (mock.Mock(side_effect=ValueError("not JSON")), *(mock.Mock(return_value=bad) for bad in (
                gone, elsewhere, {**data(), "flags": []}, {**data(), "effect": "other"}, {"flags": data()["flags"]}, {"effect": EFFECT}, []))):
            with mock.patch.object(gen, "load", load), \
                    mock.patch.object(gen, "OUT", mock.Mock(write_text=mock.Mock(side_effect=AssertionError))), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gen.main(), 1)
            self.assertIn("FAIL", err.getvalue())
        self.assertEqual(gen.OUT.read_bytes(), before)


class TestEffect(unittest.TestCase):
    def test_effect_sets_exactly_the_data(self):
        done = [(scope, flag) for scope, flag, _ in set_flags()]
        self.assertEqual(len(done), len(set(done)), "a flag is set twice")
        self.assertEqual(set(done), set(flags()))

    def test_effect_only_sets_flags_of_existing_countries(self):
        root, = tree(EFFECTS)
        self.assertEqual(root.key, EFFECT)
        for node, above in descend(children_of(root)):
            if not isinstance(node.value, list):
                self.assertTrue(node.key in SETS or (node.key, node.value) == ("exists", "yes"), node.key)
        for scope, flag, above in set_flags():
            if scope != "global":
                self.assertEqual([n.key for n in above], [scope, "if"], flag)
                limit, = get_nodes(children_of(above[1]), "limit")
                self.assertEqual([(n.key, n.value) for n in children_of(limit)], [("exists", "yes")])


class TestScenario(unittest.TestCase):
    def block(self):
        actions, = tree(SCENARIO)
        startup, = children_of(actions)
        self.assertEqual(startup.key, "on_startup")
        effect, = children_of(startup)
        node, = children_of(effect)
        self.assertEqual(node.key, "if")
        return node

    def test_only_the_1938_start_runs_it(self):
        limit, = get_nodes(children_of(self.block()), "limit")
        self.assertEqual([s for s in STARTS if runs(limit, s)], ["1938"])

    def test_limit_uses_no_scripted_trigger(self):
        limit, = get_nodes(children_of(self.block()), "limit")
        self.assertEqual({n.key for n in walk_nodes(children_of(limit))}, {"has_start_date", "NOT", "has_global_flag"})

    def test_window_matches_the_scripted_trigger(self):
        limit, = get_nodes(children_of(self.block()), "limit")
        trigger, = get_nodes(tree("common/scripted_triggers/DHGE_scenario_triggers.txt"), "DHGE_start_1938")
        dates = [[(n.op, n.value) for n in children_of(x) if n.key == "has_start_date"] for x in (limit, trigger)]
        self.assertEqual(*dates)

    def test_nothing_else_calls_the_ledger(self):
        callers = [p.name for p in sorted(MOD.rglob("*.txt"))
                   if p.name != Path(EFFECTS).name and EFFECT in read_text_lossless(p)[0]]
        self.assertEqual(callers, [Path(SCENARIO).name])


if __name__ == "__main__":
    unittest.main()
