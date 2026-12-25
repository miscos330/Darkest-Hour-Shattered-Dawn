"""Days 3-8 of the 1938 plot: events .21 .57 .22 .23 .71 .27 .72 .24, played by a small interpreter over the script."""

from __future__ import annotations

import itertools
import random
import re
import unittest
from pathlib import Path

from tools.pdx_parser import Node, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
EVENTS = MOD / "events/DHGE_s38_ger_week.txt"
AUTUMN = MOD / "events/DHGE_s38_ger_autumn.txt"
TEXTS = MOD / "common/scripted_localisation/DHGE_s38_week.txt"
SUPER_TEXTS = MOD / "common/scripted_localisation/DHGE_redux_ui_loc.txt"
LANGS = ("simp_chinese", "english")
P = "DHGE_s38_"
E = "DHGE_s38_ger."
WINDOW = {"21": 20, "57": 20, "22": 20, "23": 21, "71": 22, "27": 23, "72": 24, "24": 25}
TOO_LATE = "DHGE_s38_week_too_late"
# Other owners' effects that only need to be seen here. Everything else is read from the mod.
STUBS = {P + n for n in ("refresh_effect", "advance_effect", "debt_effect", "regiment_check_effect", "board_update_effect")}
# number in an effect line -> what it is in the script
NUMBERS = {
    "simp_chinese": {
        "外国信用": "credit", "边境紧张": "border", "第三军区信任": "seat_wk3", "总参谋部信任": "seat_gs",
        "奥斯特的人信任": "seat_ost", "谈判筹码": "chips", "债务": "debt", "稳定度": "stability", "服从": "obey",
    },
    "english": {
        "foreign credit": "credit", "border tension": "border", "third military district trust": "seat_wk3",
        "general staff trust": "seat_gs", "trust of oster's people": "seat_ost", "bargaining chips": "chips",
        "debt": "debt", "stability": "stability", "obedience": "obey",
    },
}


def children(node: Node) -> list[Node]:
    return node.value if isinstance(node.value, list) else []


def scalar(node: Node) -> str:
    return strip_quotes(node.value)


def loc(lang: str) -> dict[str, str]:
    raw = (MOD / f"localisation/{lang}/DHGE_s38_week_l_{lang}.yml").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"{lang}: no BOM"
    rows = re.findall(r'^ ([\w.]+):0 "(.*)"$', raw.decode("utf-8-sig").replace("\r\n", "\n"), re.M)
    out = dict(rows)
    assert len(out) == len(rows), f"{lang}: duplicate key"
    return out


LOC = {lang: loc(lang) for lang in LANGS}
EVENT = {next(scalar(c) for c in e.value if c.key == "id").removeprefix(E): e.value
         for e in parse_file(EVENTS) if e.key == "country_event"}
TEXT = {next(scalar(c) for c in d.value if c.key == "name"): [c.value for c in d.value if c.key == "text"]
        for d in parse_file(TEXTS)}
SUPER = {next(scalar(c) for c in d.value if c.key == "name"): [c.value for c in d.value if c.key == "text"]
         for d in parse_file(SUPER_TEXTS) if d.key == "defined_text"}
EFFECT = {n.key: n.value for fp in sorted((MOD / "common/scripted_effects").glob("DHGE_s38_*.txt"))
          for n in parse_file(fp) if isinstance(n.value, list)}


class Game:
    """One Germany. Unset variables are 0; an unknown trigger or effect is an error, never ignored."""

    def __init__(self, flags=(), rolls=0, **numbers):
        self.flags = {P + f for f in flags}
        self.world: set[str] = set()
        self.vars = {P + k: v for k, v in numbers.items()}
        self.temp: dict[str, float] = {}
        self.stability = 0.0
        self.people = {"GER_Adolf_Hitler"}
        self.trace: list[tuple] = []
        self.tips: list[str] = []
        self.rolls = rolls

    def get(self, name: str) -> float:
        try:
            return float(name)
        except ValueError:
            return self.temp.get(name, self.vars.get(name, 0))

    def true(self, nodes: list[Node]) -> bool:
        return all(self.one(n) for n in nodes)

    def one(self, n: Node) -> bool:
        k = n.key
        if k == "NOT":
            return not any(self.one(c) for c in n.value)
        if k == "OR":
            return any(self.one(c) for c in n.value)
        if k in ("AND", "limit"):
            return self.true(n.value)
        if k == "check_variable":
            (c,) = n.value
            a, b = self.get(c.key), self.get(c.value)
            return {"=": a == b, ">": a > b, "<": a < b}[c.op]
        if k == "has_country_flag":
            return n.value in self.flags
        if k == "has_global_flag":
            return n.value in self.world
        if k == "has_character":
            return n.value in self.people
        raise AssertionError(f"line {n.line}: trigger {k}")

    def run(self, nodes: list[Node]) -> None:
        taken = False
        for n in nodes:
            k = n.key
            if k in ("if", "else_if", "else"):
                if k == "if":
                    taken = False
                if not taken and all(self.true(c.value) for c in n.value if c.key == "limit"):
                    taken = True
                    self.run([c for c in n.value if c.key != "limit"])
            elif k in ("name", "trigger", "log"):
                pass
            elif k == "hidden_effect":
                self.run(n.value)
            elif k == "custom_effect_tooltip":
                self.tips.append(scalar(n))
            elif k in ("set_variable", "add_to_variable", "set_temp_variable"):
                (c,) = n.value
                store = self.temp if k == "set_temp_variable" else self.vars
                store[c.key] = self.get(c.value) + (self.vars.get(c.key, 0) if k == "add_to_variable" else 0)
            elif k == "set_country_flag":
                self.flags.add(n.value if isinstance(n.value, str) else next(c.value for c in n.value if c.key == "flag"))
            elif k == "clr_country_flag":
                self.flags.discard(n.value)
            elif k == "add_stability":
                self.stability += float(n.value)
            elif k == "retire_character":
                self.people.remove(n.value)
            elif k == "random_list":
                self.run(n.value[self.rolls].value)
            elif k in STUBS:
                self.trace.append((k.removeprefix(P), self.get(P + "at"), self.get(P + "open")))
                if k == P + "debt_effect":
                    change = self.temp[P + "debt_change"]
                    self.vars[P + "debt"] = self.get(P + "debt") + change
                    self.trace.append(("debt", change, self.temp[P + "debt_reason"]))
            elif k in EFFECT:
                self.run(EFFECT[k])
            else:
                raise AssertionError(f"line {n.line}: effect {k}")

    def numbers(self) -> dict[str, float]:
        out = {k: self.get(P + k) for k in set(NUMBERS["english"].values()) - {"stability"}}
        return out | {"stability": round(self.stability * 100)}

    def options(self, event: str) -> dict[str, list[Node]]:
        out = {}
        for o in (c.value for c in EVENT[event] if c.key == "option"):
            if all(self.true(c.value) for c in o if c.key == "trigger"):
                name = next(scalar(c) for c in o if c.key == "name")
                assert name not in out
                out[name] = o
        return out

    def pick(self, name: str) -> str:
        for text in TEXT[name]:
            if all(self.true(c.value) for c in text if c.key == "trigger"):
                return next(scalar(c) for c in text if c.key == "localization_key")
        raise AssertionError(f"{name}: no text")

    def render(self, key: str, lang: str, used: set | None = None) -> str:
        def part(m):
            choice = self.pick(m[1])
            if used is not None:
                used.add((m[1], choice))
            return LOC[lang][choice] if choice else ""

        text = re.sub(r"\[This\.(\w+)\]", part, LOC[lang][key])
        return re.sub(r"\[\?(\w+)\|0\]", lambda m: f"{self.get(m[1]):.0f}", text).replace("\\n", "\n")


AFTER = {"alive": ("hide", "photo", "doctor"), "killed": ("admit", "blame", "silent"), "escaped": ("seal",)}
COMES = {  # what the queue asks for before it opens the window (contract, section 3)
    "21": lambda g: P + "goring_yes" not in g.flags and P + "outcome_escaped" not in g.flags,
    "57": lambda g: P + "goring_yes" not in g.flags and P + "outcome_escaped" in g.flags,
    "22": lambda g: P + "goring_yes" in g.flags,
    "23": lambda g: True,
    "71": lambda g: P + "after_silent" in g.flags,
    "27": lambda g: P + "outcome_escaped" in g.flags,
    "72": lambda g: P + "halt_partial" in g.flags,
    "24": lambda g: True,
}


def states(event: str):
    """Every mix of the flags the texts look at, each with random receipts, that lets the event come."""
    rng = random.Random(1938)
    outcomes = [(o, a) for o, afters in AFTER.items() for a in afters]
    for (outcome, after), word, goring, partner, halt, back in itertools.product(
            outcomes, ("ss", "truth", "ill"), (0, 1), (0, 1), ("halt", "partial", "war"), (0, 1)):
        flags = {f"outcome_{outcome}", f"after_{after}", f"word_{word}", f"halt_{halt}"}
        flags |= {"goring_yes"} if goring else set()
        flags |= {"phone_yes"} if partner else {"gestapo_yes"}
        flags |= {"regiment_back"} if back and halt == "partial" else set()
        flags |= {f"promise_{p}" for p in ("east", "orders", "immunity") if rng.random() < 0.5}
        flags |= {f"doctors_{rng.choice(('stop', 'ignored', 'veterans'))}"}
        if outcome == "escaped" and rng.random() < 0.5:
            flags |= {"gor_trap_caught"} if goring else {"gor_trap_failed"}
        weights = rng.choice(((1, 1, 1, 1), (0, 1, 8, 1), (0, 1, 2, 4), (0, 5, 1, 0)))
        r = {f"r{i}": rng.choices(range(4), weights)[0] for i in range(2, 10)}
        grave = {"a_26": rng.randint(1, 3)} if outcome == "killed" else {}
        g = Game(flags, r1=2, **r, **grave, obey=50, credit=45, border=60, seat_gs=50, seat_wk3=60, seat_ost=60, debt=72, gor_stage=1)
        if COMES[event](g):
            if WINDOW[event] > 24:
                g.run(EFFECT[P + "count_receipts_effect"])
                g.trace.clear()
            g.vars[P + "open"] = WINDOW[event]
            yield g


def said(tips: list[str], lang: str) -> dict[str, int]:
    names = NUMBERS[lang]
    text = " ".join(LOC[lang][t] for t in tips).lower()
    return {names[n]: int(v) for n, v in re.findall(rf"({'|'.join(names)}) ([+-]\d+)", text)}


class TestWindows(unittest.TestCase):
    def test_the_events_wait_for_the_queue(self):
        self.assertEqual(set(EVENT), set(WINDOW))
        for event, nodes in EVENT.items():
            fields = {n.key: n.value for n in nodes}
            with self.subTest(event):
                self.assertEqual((fields["is_triggered_only"], fields["timeout_days"]), ("yes", "2"))
                self.assertNotIn("trigger", fields)  # a refused event would leave the queue shut

    def test_an_old_window_can_do_nothing(self):
        for event, index in WINDOW.items():
            for g in itertools.islice(states(event), 0, None, 7):
                for now in (0, index - 1, index + 1, 99):
                    g.vars[P + "open"] = now
                    options = g.options(event)
                    self.assertEqual(list(options), [TOO_LATE], event)
                    before = (dict(g.vars), set(g.flags), g.stability)
                    g.run(options[TOO_LATE])
                    self.assertEqual((g.vars, g.flags, g.stability), before)
                    self.assertEqual(g.trace, [])

    def test_every_answer_closes_its_window_and_moves_the_queue_once(self):
        for event, index in WINDOW.items():
            for g0 in states(event):
                names = set(g0.options(event))
                self.assertTrue(names and TOO_LATE not in names, event)
                for name, roll in itertools.product(names, (0, 1)):
                    g = replay(g0, roll)
                    g.run(g.options(event)[name])
                    calls = [t for t in g.trace if t[0] in ("refresh_effect", "advance_effect")]
                    self.assertEqual(calls, [("refresh_effect", index, 0), ("advance_effect", index, 0)], name)


def replay(g: Game, roll: int = 0) -> Game:
    new = Game(rolls=roll)
    new.flags, new.vars, new.world = set(g.flags), dict(g.vars), set(g.world)
    return new


class TestEffects(unittest.TestCase):
    def test_effect_lines_name_every_number_that_changes(self):
        seen = set()
        for event in WINDOW:
            for g0 in states(event):
                for name in g0.options(event):
                    g = replay(g0, 1)
                    before = g.numbers()
                    g.run(g.options(event)[name])
                    moved = {k: v - before[k] for k, v in g.numbers().items() if v != before[k]}
                    if event == "24":  # paid when the receipts were counted
                        self.assertEqual(moved, {})
                        moved = {"obey": g0.get(P + "obey") - 50} if g0.get(P + "obey") != 50 else {}
                    for lang in LANGS:
                        self.assertEqual(said(g.tips, lang), moved, (name, lang, g.tips))
                    seen.update(g.tips)
        tips = {k for k in LOC["english"] if k.endswith("_tt") and k != TOO_LATE + "_tt"}
        self.assertEqual(seen, tips)

    def test_the_fritsch_file_is_only_promised_where_the_focus_can_open(self):
        tree = parse_file(MOD / "common/national_focus/DHGE_GER_sep38_focus.txt")
        focus = next(n.value for n in walk_nodes(tree) if n.key == "focus" and isinstance(n.value, list)
                     and any(c.key == "id" and c.value == "DHGE_GER_s38_fritsch_file" for c in n.value))
        branch = next(n.value for n in focus if n.key == "allow_branch")
        for flag, r8 in itertools.product(("gestapo_yes", "phone_yes"), (0, 1, 3)):
            opens = Game({flag}).true(branch)
            for letter in "ab":
                g = Game({flag, "goring_yes"}, open=20, r8=r8)
                g.run(g.options("22")[f"{E}22.{letter}"])
                for lang, words in (("simp_chinese", ("以后",)), ("english", ("later",))):
                    said_later = any(w in LOC[lang][t] for t in g.tips for w in words)
                    self.assertEqual(said_later, opens, (flag, letter, r8, lang))

    def test_the_question_of_the_receipts_knows_the_funeral(self):
        for answer, words in ((1, "guard at the grave"), (2, "where will he be buried"), (3, "where are the ashes")):
            g = Game({"m2_success", "outcome_killed"}, a_26=answer)
            self.assertIn(words, LOC["english"][g.pick(P + "w24_who")])

    def test_goering_comes_to_berlin_or_not(self):
        g0 = Game({"outcome_escaped"}, open=20, gor_stage=1)
        dice = next(n for n in walk_nodes(EVENT["57"]) if n.key == "random_list").value
        self.assertEqual([n.key for n in dice], ["35", "65"])
        self.assertTrue(all("35%" in LOC[lang][E + "57.a_tt"] for lang in LANGS))
        for roll, held, stage in ((0, True, 0), (1, False, 2)):
            g = replay(g0, roll)
            g.run(g.options("57")[E + "57.a"])
            self.assertEqual((P + "goring_yes" in g.flags, g.get(P + "gor_stage")), (held, stage))
            g.flags.add(P + "halt_halt")
            first = g.render(E + "23.d", "english").split("\n")[0]
            self.assertIn("Göring got off" if held else "did not land", first)

    def test_the_air_force_card(self):
        for event, letter, free, wanted in (("57", "c", (0, 3), 1), ("22", "b", (0, 1, 3), 2)):
            for r8 in range(4):
                g = Game(open=20, r8=r8, obey=50, seat_ost=60)
                options = g.options(event)
                self.assertEqual(E + event + "." + letter in options, r8 in free, (event, r8))
                if r8 in free:
                    g.run(options[E + event + "." + letter])
                    self.assertEqual(g.get(P + "r8"), wanted)

    def test_the_death_becomes_public(self):
        g = Game({"outcome_killed", "after_silent"}, open=22)
        g.run(g.options("71")[E + "71.a"])
        self.assertEqual(g.people, set())

    def test_reservists_who_stay_cost_money_under_reason_11(self):
        g = Game(open=21)
        g.run(g.options("23")[E + "23.b"])
        self.assertIn(("debt", 1, 11), g.trace)

    def test_the_regiment_is_told_as_it_was_settled(self):
        for back in (True, False):
            g = Game({"halt_partial"} | ({"regiment_back"} if back else set()), open=24)
            self.assertEqual(list(g.options("72")), [E + "72." + ("a" if back else "b")])
            self.assertIn("has come back" if back else "still on the other side", g.render(E + "72.d", "english"))


class TestReceipts(unittest.TestCase):
    def test_result_by_the_rule_of_the_book(self):
        for r in itertools.product(range(4), repeat=5):
            cards = (2, *r, *r[:3])
            g = Game(obey=50, **{f"r{i}": v for i, v in enumerate(cards, 1)})
            g.run(EFFECT[P + "count_receipts_effect"])
            obey, refuse = cards.count(2), cards.count(3)
            result, pay = ("split", 0) if refuse >= 3 else ("success", 10) if obey >= 6 else ("waiting", -10)
            self.assertEqual({f for f in g.flags if "_m2_" in f}, {P + "m2_closed", P + "m2_" + result}, cards)
            self.assertEqual((g.get(P + "n_obey"), g.get(P + "n_refuse"), g.get(P + "obey")), (obey, refuse, 50 + pay))

    def test_counted_once_and_never_after_an_abort(self):
        g = Game(obey=50, r1=2)
        g.run(EFFECT[P + "count_receipts_effect"])
        g.vars[P + "r5"] = 2
        g.run(EFFECT[P + "count_receipts_effect"])
        self.assertEqual((g.get(P + "obey"), g.get(P + "n_obey")), (40, 1))
        g = Game(obey=50)
        g.world.add(P + "plot_aborted")
        g.run(EFFECT[P + "count_receipts_effect"])
        self.assertEqual((g.flags, g.get(P + "obey")), (set(), 50))


class TestTexts(unittest.TestCase):
    def test_every_state_reads_well_and_every_paragraph_is_reached(self):
        for lang in LANGS:
            used = set()
            for event in WINDOW:
                for g in states(event):
                    text = g.render(E + event + ".d", lang, used)
                    where = (lang, event, text)
                    self.assertNotRegex(text, r"[\[\]]|\n\n|^\n|\n$|  | \n|。。|\.\.", where)
                    if lang == "simp_chinese":
                        # 34 characters in a line; about 28 lines keep the frame on a 1080 screen (scout_ui.md)
                        self.assertLess(sum(-(-len(p) // 34) for p in text.split("\n")), 20, where)
                        self.assertLess(len(text), 350, where)
            wanted = {(name, next(scalar(c) for c in t if c.key == "localization_key"))
                      for name, texts in TEXT.items() if name != P + "week_result" and P + "w190_" not in name for t in texts}
            self.assertEqual(used, wanted)

    def test_page_of_the_untold_routes_names_each_command_with_its_receipt(self):
        for lang, words in (("simp_chinese", ("没有回音", "观望", "服从", "拒绝")),
                            ("english", ("has not been heard from", "is waiting", "obeys", "refuses"))):
            for i, card in itertools.product(range(2, 10), range(4)):
                self.assertEqual(LOC[lang][Game(**{f"r{i}": card}).pick(f"{P}w190_r{i}")], words[card])

    def test_mission_names_every_result_of_the_count(self):
        for lang, parts in (("simp_chinese", ("服从 +10；", "拒绝的不超过两部、服从的又不够六部，服从 -10；", "三部以上拒绝，内战一触即发",
                                              "希特勒在逃时，服从不够六部，也由军队接管政府。")),
                            ("english", ("obedience +10.", "No more than two refuse, but fewer than six obey: obedience -10.",
                                         "Three or more refuse: civil war is about to break out",
                                         "While Hitler is at large, fewer than six obeying also means that the army takes over"))):
            text = (MOD / f"localisation/{lang}/DHGE_s38_border_l_{lang}.yml").read_text(encoding="utf-8-sig")
            line = re.search(r'^ DHGE_s38_m_nine_receipts_desc:0 "(.*)"$', text, re.M)[1]
            for part in parts:
                self.assertIn(part, line)

    def test_a_free_hitler_makes_five_commands_too_few(self):
        """The rule itself, and the page about his speech that has to name it before the count."""
        for flags, ends in (({"outcome_escaped"}, True), ({"outcome_escaped", "rescued"}, False), ({"outcome_alive"}, False)):
            g = Game({*flags, "m2_waiting"})
            g.run(EFFECT[P + "crisis_split_effect"])
            self.assertEqual(P + "end_civil_war" in g.flags, ends, flags)
        for word in ("ill", "ss"):
            g = Game({"outcome_escaped", "word_" + word}, open=23)
            g.run(g.options("27")[E + "27.a"])
            for lang, part in (("simp_chinese", "就由军队接管政府"), ("english", "fewer than six commands obey, the army takes over")):
                self.assertIn(part, "".join(LOC[lang][t] for t in g.tips))

    def test_super_event_81_has_its_own_words_only_after_the_coup_of_1938(self):
        def row(name, number, coup):
            for text in SUPER[name]:
                asks = [c for t in text if t.key == "trigger" for c in t.value]
                self.assertLessEqual({c.key for c in asks}, {"check_variable", P + "coup_done"})
                if all(coup if c.key == P + "coup_done" else c.value[0].value == str(number) for c in asks):
                    return next(scalar(c) for c in text if c.key == "localization_key")

        for part in ("Quote", "Btn"):
            name = "DHGE_GetSuperEvent" + part
            for number in range(1, 145):
                old = f"DHGE_SE_{number:02}_{part.upper()}"
                self.assertEqual(row(name, number, False), old)
                self.assertEqual(row(name, number, True), f"{P}se_81_{part.lower()}" if number == 81 else old)
        self.assertEqual(row("DHGE_GetSuperEventTitle", 81, True), "DHGE_SE_81_TITLE")

    def test_every_answer_has_its_result(self):
        # .25 and .26 stand beside .27 in the queue but live in the file of the autumn.
        codes = {c.value for n in walk_nodes([*(x for e in EVENT.values() for x in e), *parse_file(AUTUMN)]) if n.key == "set_variable"
                 for c in children(n) if c.key == P + "week_answer"}
        for code in codes:
            self.assertEqual(Game(week_answer=int(code)).pick(P + "week_result"), f"{P}week_result_{code}")
        self.assertEqual({f"{P}week_result_{c}" for c in codes}, {k for k in LOC["english"] if "week_result_" in k})

    def test_keys(self):
        self.assertEqual(set(LOC["simp_chinese"]), set(LOC["english"]))
        asked = {scalar(n) for nodes in EVENT.values() for n in walk_nodes(nodes)
                 if n.key in ("title", "desc", "name", "custom_effect_tooltip")}
        asked |= {scalar(n) for texts in TEXT.values() for t in texts for n in t if n.key == "localization_key"} - {""}
        asked |= {P + "se_81_quote", P + "se_81_btn"}
        self.assertEqual(asked, set(LOC["english"]))
        for key in LOC["english"]:
            parts = [sorted(re.findall(r"\[[^\]]+\]", LOC[lang][key])) for lang in LANGS]
            self.assertEqual(parts[0], parts[1], key)

    def test_words(self):
        for key, text in LOC["simp_chinese"].items():
            self.assertNotRegex(text, r"不是[^。]*而是|不仅|\d{2,}月", key)
        for key, text in LOC["english"].items():
            self.assertNotRegex(text, r"[\u4e00-\u9fff]|TODO|placeholder", key)


if __name__ == "__main__":
    unittest.main()
