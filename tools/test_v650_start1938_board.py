"""The board of the 1938 plot (receipts, dice, promises, buttons, texts) and the focus tree DHGE_GER_sep38.

The scripts are run by a small interpreter that knows exactly the words they use and stops at any other word.
"""

from __future__ import annotations

import itertools
import json
import re
import tempfile
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

from tools import check_mod
from tools._paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR, skip_unless_assets
from tools.pdx_parser import Node, parse_file, strip_quotes, walk_nodes

REPO = Path(__file__).resolve().parent.parent
MOD = REPO / "mod"
EFFECTS = "common/scripted_effects/DHGE_s38_board_effects.txt"
EVENTS = "events/DHGE_s38_ger_board.txt"
SGUI = "common/scripted_guis/DHGE_s38_board_gui.txt"
GUI = "interface/DHGE_s38_board.gui"
TEXTS = "common/scripted_localisation/DHGE_s38_board.txt"
CATEGORY = "common/decisions/categories/DHGE_s38_board_cat.txt"
TREE = "common/national_focus/DHGE_GER_sep38_focus.txt"
LOC = "localisation/{0}/DHGE_s38_board_l_{0}.yml"
NIGHT = REPO / "tools/data/s38_first_night.json"
BLANK, WAITS, OBEYS, REFUSES = range(4)
STATES = {"blank": BLANK, "wait": WAITS, "obey": OBEYS, "refuse": REFUSES}
P = "DHGE_s38_"


@lru_cache(None)
def parsed(rel: str) -> list[Node]:
    return parse_file(MOD / rel)


def child(node: Node | list[Node], key: str):
    nodes = node.value if isinstance(node, Node) else node
    return next((n.value for n in nodes if n.key == key), None)


@lru_cache(None)
def effects() -> dict[str, list[Node]]:
    return {n.key: n.value for n in parsed(EFFECTS)}


@lru_cache(None)
def events() -> dict[str, list[Node]]:
    return {child(n, "id"): child(n, "immediate") for n in parsed(EVENTS) if n.key == "country_event"}


@lru_cache(None)
def window() -> Node:
    return parsed(SGUI)[0].value[0]


@lru_cache(None)
def defined_texts() -> dict[str, list[tuple[list[Node], str]]]:
    return {child(n, "name"): [(child(t, "trigger") or [], child(t, "localization_key").strip('"')) for t in n.value if t.key == "text"]
            for n in parsed(TEXTS)}


@lru_cache(None)
def loc(lang: str) -> dict[str, str]:
    raw = (MOD / LOC.format(lang)).read_text(encoding="utf-8-sig")
    return {m[1]: m[2].replace('\\"', '"') for m in re.finditer(r'^ (\w[\w.]*):0 "(.*)"$', raw, re.M)}


class Germany:
    """One country. dice: the weights of the next random_list pick, by position; later: events with a delay."""

    ELSEWHERE = {"DHGE_s38_refresh_effect", "DHGE_s38_debt_effect", "DHGE_s38_regiment_check_effect"}

    def __init__(self, flags=(), dice=(), **numbers):
        self.vars = {P + k: float(v) for k, v in numbers.items()}
        self.temp: dict[str, float] = {}
        self.flags = {P + f for f in flags}
        self.globals: set[str] = set()
        self.dice = list(dice)
        self.weights: list[list[float]] = []
        self.later: list[tuple[str, int]] = []
        self.calls: list[tuple[str, dict[str, float]]] = []

    def __getitem__(self, name):
        return self.vars.get(P + name, 0)

    def number(self, word: str) -> float:
        try:
            return float(word)
        except ValueError:
            return self.temp.get(word, self.vars.get(word, 0))

    # ---- conditions
    def met(self, nodes) -> bool:
        return all(self.one(n) for n in nodes)

    def one(self, n: Node) -> bool:
        if n.key == "NOT":
            return not any(self.one(c) for c in n.value)
        if n.key == "OR":
            return any(self.one(c) for c in n.value)
        if n.key == "has_country_flag":
            return n.value in self.flags
        if n.key == "has_global_flag":
            return n.value in self.globals
        if n.key == "check_variable":
            (c,) = n.value
            left, right = self.number(c.key), self.number(c.value)
            return {"=": left == right, "<": left < right, ">": left > right}[c.op]
        if n.key in ("DHGE_s38_plot_line", "original_tag", "is_ai"):
            return {"DHGE_s38_plot_line": "DHGE_s38_call_missed" in self.globals, "original_tag": n.value == "GER", "is_ai": n.value == "no"}[n.key]
        raise AssertionError(f"unknown trigger {n.key} in line {n.line}")

    # ---- effects
    def run(self, nodes) -> "Germany":
        done = True
        for n in nodes:
            if n.key in ("if", "else_if", "else"):
                if n.key == "if":
                    done = False
                if not done and self.met(child(n, "limit") or []):
                    done = True
                    self.run([c for c in n.value if c.key != "limit"])
                continue
            self.do(n)
        return self

    def do(self, n: Node) -> None:
        key = n.key
        m = re.fullmatch(r"(set|add_to|subtract_from|multiply|clamp)(_temp)?_variable", key)
        if m:
            target = self.temp if m[2] else self.vars
            if m[1] == "clamp":
                name = child(n, "var")
                target[name] = min(max(self.number(name), self.number(child(n, "min"))), self.number(child(n, "max")))
                return
            (c,) = n.value
            old, value = target.get(c.key, 0), self.number(c.value)
            target[c.key] = {"set": value, "add_to": old + value, "subtract_from": old - value, "multiply": old * value}[m[1]]
        elif key == "random_list":
            arms = [c for c in n.value if c.key != "seed"]
            self.weights.append([self.number(c.key) for c in arms])
            self.run(arms[self.dice.pop(0)].value)
        elif key == "country_event":
            name, hours = (n.value, 0) if isinstance(n.value, str) else (child(n, "id"), int(child(n, "hours") or 0))
            if hours:
                self.later.append((name, hours))
            else:
                self.run(events()[name])
        elif key == "set_country_flag":
            self.flags.add(n.value)
        elif key == "clr_country_flag":
            self.flags.discard(n.value)
        elif key in effects():
            self.run(effects()[key])
        elif key in self.ELSEWHERE:
            self.calls.append((key, dict(self.temp)))
        elif key == "hidden_effect":
            self.run(n.value)
        elif key not in ("log", "custom_effect_tooltip"):
            raise AssertionError(f"unknown effect {key} in line {n.line}")

    def click(self, button: str) -> "Germany":
        if not self.enabled(button):
            raise AssertionError(f"{button} is grey")
        return self.run(child(child(window(), "effects"), f"{P}{button}_click"))

    def enabled(self, button: str) -> bool:
        return self.met(child(child(window(), "triggers"), f"{P}{button}_click_enabled"))

    def arrive(self) -> "Germany":
        name, _hours = self.later.pop(0)
        return self.run(events()[name])

    def text(self, name: str) -> str:
        """The key a defined text picks."""
        return next(key for trigger, key in defined_texts()[name] if self.met(trigger))


def board(flags=(), dice=(), sel=0, **numbers) -> Germany:
    """30 September 9:00, with a command already selected by a click."""
    ger = Germany(("agenda_open", *flags), dice, **{"obey": 50, "agenda": 2, "calls": 2, "due": 19, "seat_ost": 60, "r1": OBEYS} | numbers)
    ger.globals = {"DHGE_s38_call_missed", "DHGE_s38_coup_succeeded"}
    return ger.click(f"row{sel}") if sel else ger


DICE = {OBEYS: 0, WAITS: 1, REFUSES: 2}  # receipt -> place in the random list


def night_formula(command: int):
    """The chance of the approved text for a first call that nobody listens to, as a function of the game state."""
    var = f"f{command}" if command in (3, 4, 5, 6) else f"r{command}"
    rule = next(r["weights"]["obey"] for r in json.loads(NIGHT.read_text(encoding="utf-8"))["random"] if r["var"] == var)
    inner = re.search(r"Math\.min\(95,(.*)\)\):0$", rule)[1]
    inner = re.sub(r"-\(phone=='no'&&[^?]*\?20:0\)", "", inner)
    inner = re.sub(r"\((\w+=='\w+')\?(-?\d+):0\)", r"(\2 if \1 else 0)", inner)
    code = compile(inner, var, "eval")
    return lambda **state: min(95, max(5, eval(code, {}, state)))


class TestChances(unittest.TestCase):
    def test_a_first_call_has_the_chance_of_the_approved_text(self):
        for command in range(2, 10):
            formula = night_formula(command)
            for signed, word, goring, call, front in itertools.product(("yes", "no"), ("ss", "truth", "ill"), ("yes", "no"), (-20, 0, 20), (0, 10)):
                flags = [f"word_{word}"] + ["signed_yes"] * (signed == "yes") + ["goring_yes"] * (goring == "yes")
                want = formula(signed=signed, word=word, goring=goring, call=call, front=front)
                ger = board(flags, sel=command, call=call, front=front)
                self.assertEqual(ger["sel_call"], want, (command, flags, call, front))

    def test_the_evening_round_counts_as_an_earlier_call(self):
        called = {"front": {3, 4, 5, 6}, "wide": {2, 3, 5, 6, 7, 9}, "hard": {2, 3, 4, 5, 6, 8}}
        for plan, commands in called.items():
            for command in range(2, 10):
                before, after = board(sel=command, call=20)["sel_call"], board([f"plan_{plan}"], sel=command, call=20)["sel_call"]
                self.assertEqual(before - after, 10 if command in commands and before < 95 else before - after, (plan, command))
                self.assertEqual(before > after, command in commands, (plan, command))

    def test_an_officer_has_twenty_more_inside_the_limits(self):
        for command, call in itertools.product(range(2, 10), (-40, 0, 40)):
            ger = board(sel=command, call=call)
            raw = {2: 80, 3: 50, 4: 10, 5: 45, 6: 45, 7: 55, 8: 30, 9: 50}[command] + call + 20
            self.assertEqual(ger["sel_officer"], min(95, max(5, raw)))

    def test_a_miss_is_one_third_refusal(self):
        for call in (-100, -7, 0, 100):
            ger = board(sel=5, call=call, dice=[0]).click("btn_call")
            (obey, wait, refuse), chance = ger.weights[0], min(95, max(5, 45 + call))
            self.assertAlmostEqual(obey / (obey + wait + refuse), chance / 100)
            self.assertAlmostEqual(wait, 2 * refuse)
            self.assertGreater(min(obey, wait, refuse), 0)


class TestReceipts(unittest.TestCase):
    WORTH = {BLANK: 0, WAITS: 0, OBEYS: 5, REFUSES: -5}

    def change(self, command, old, new):
        ger = board(**{f"r{n}": BLANK for n in range(2, 10)} | {f"r{command}": old})
        ger.temp = {P + "which": float(command), P + "new": float(new)}
        return ger.run(effects()["DHGE_s38_set_receipt_effect"])

    def test_obedience_follows_every_change(self):
        for command, old, new in itertools.product(range(2, 10), range(4), range(4)):
            ger = self.change(command, old, new)
            self.assertEqual(ger[f"r{command}"], new)
            self.assertEqual(ger["obey"] - 50, self.WORTH[new] - self.WORTH[old], (command, old, new))
            self.assertEqual([ger[f"r{n}"] for n in range(2, 10) if n != command], [BLANK] * 7)

    def test_the_request_is_used_up(self):
        ger = self.change(4, WAITS, OBEYS).run(effects()["DHGE_s38_set_receipt_effect"])
        self.assertEqual((ger["r4"], ger["obey"]), (OBEYS, 55))

    def test_a_wrong_number_changes_nothing(self):
        ger = self.change(1, BLANK, REFUSES)
        self.assertEqual([ger[f"r{n}"] for n in range(1, 10)] + [ger["obey"]], [BLANK] * 9 + [50])

    def test_the_regiment_and_the_selected_row_hear_of_it(self):
        ger = board(sel=4, r4=WAITS)
        dirty = ger["dirty"]
        ger.temp |= {P + "which": 4.0, P + "new": 2.0}
        ger.run(effects()["DHGE_s38_set_receipt_effect"])
        self.assertIn("DHGE_s38_regiment_check_effect", [k for k, _t in ger.calls])
        self.assertEqual(ger["sel_state"], OBEYS)
        self.assertGreater(ger["dirty"], dirty)


class TestCall(unittest.TestCase):
    def test_every_answer(self):
        for command, answer in itertools.product(range(2, 10), DICE):
            ger = board(sel=command, dice=[DICE[answer]]).click("btn_call")
            self.assertEqual(ger[f"r{command}"], answer)
            self.assertEqual((ger["calls"], ger["agenda"], ger["call_to"]), (1, 2, 0))
            self.assertEqual((ger["note"], ger["note_cmd"]), (answer, command))
            self.assertIn("DHGE_s38_refresh_effect", [k for k, _t in ger.calls])

    def test_each_call_makes_the_next_one_harder(self):
        ger = board(sel=7, calls=3, dice=[1, 1, 1])
        seen = [ger["sel_call"]]
        for _ in range(3):
            seen.append(ger.click("btn_call")["sel_call"])
        self.assertEqual(seen, [55, 45, 35, 25])

    def test_a_refusal_ends_the_calls_but_not_the_officer(self):
        ger = board(sel=7, dice=[2]).click("btn_call")
        self.assertFalse(ger.enabled("btn_call"))
        self.assertTrue(ger.enabled("btn_officer"))


class TestOfficer(unittest.TestCase):
    def test_the_answer_comes_after_a_day_for_the_command_he_went_to(self):
        for command in range(2, 10):
            ger = board(sel=command, dice=[0]).click("btn_officer")
            self.assertEqual((ger["agenda"], ger[f"r{command}"], ger["note"]), (1, BLANK, 7))
            self.assertEqual([h for _e, h in ger.later], [24])
            self.assertEqual(ger.text(f"DHGE_s38_r{command}_note"), "DHGE_s38_note_away")
            ger.click(f"row{2 if command != 2 else 3}").arrive()
            self.assertEqual(ger[f"r{command}"], OBEYS)
            self.assertEqual((ger["obey"], ger["note"], ger["note_cmd"]), (55, 5, command))
            self.assertEqual(ger.text(f"DHGE_s38_r{command}_note"), "")
            self.assertFalse(ger.click(f"row{command}").enabled("btn_officer"))

    def test_two_officers_on_one_day(self):
        ger = board(sel=3, dice=[0, 2]).click("btn_officer").click("row8").click("btn_officer")
        self.assertFalse(ger.click("row9").enabled("btn_officer"))
        ger.arrive().arrive()
        self.assertEqual((ger["r3"], ger["r8"], ger["obey"]), (OBEYS, REFUSES, 50))

    def test_a_refusal_is_won_over_or_stays(self):
        for place, state, obey, note in ((0, OBEYS, 60, 5), (1, REFUSES, 50, 6), (2, REFUSES, 50, 6)):
            ger = board(sel=6, r6=REFUSES, dice=[place]).click("btn_officer").arrive()
            self.assertEqual((ger["r6"], ger["obey"], ger["note"]), (state, obey, note))

    def test_he_changes_nothing_where_the_answer_is_already_yes(self):
        ger = board(sel=5, r5=WAITS).click("btn_officer").click("btn_immunity").arrive()
        self.assertEqual((ger["r5"], ger["obey"], ger["note"], ger.weights), (OBEYS, 55, 11, []))

    def test_nobody_leaves_who_would_miss_the_count(self):
        self.assertTrue(board(sel=5, due=23).enabled("btn_officer"))
        late = board(sel=5, due=24)
        self.assertFalse(late.enabled("btn_officer"))
        before = dict(late.vars)
        late.run(effects()["DHGE_s38_officer_effect"])  # a click on a board that was not redrawn yet
        self.assertEqual((late.vars, late.later), (before, []))


    def test_he_still_leaves_from_the_conference_table(self):
        ger = board(["table_open"], dice=[DICE[OBEYS]], sel=5, due=25, day=9)
        ger.run(effects()["DHGE_s38_officer_effect"])
        self.assertEqual((ger["agenda"], ger["sent_5"], ger["t_note"], ger["t_note_cmd"], ger["t_note_day"]), (1, 1, 7, 5, 9))
        ger.vars["DHGE_s38_day"] = 10
        ger.arrive()
        self.assertEqual((ger["r5"], ger["t_note"], ger["t_note_day"]), (OBEYS, 5, 10))


class TestPromises(unittest.TestCase):
    def test_a_command_that_obeys_is_no_longer_in_mutiny(self):
        for n in range(2, 10):
            ger = Germany([f"mutiny_{m}" for m in range(2, 10)], **{f"r{n}": REFUSES, "obey": 50})
            for state in (REFUSES, OBEYS):
                ger.temp |= {"DHGE_s38_which": n, "DHGE_s38_new": state}
                ger.run(effects()["DHGE_s38_set_receipt_effect"])
                left = {m for m in range(2, 10) if f"DHGE_s38_mutiny_{m}" in ger.flags}
                self.assertEqual(left, set(range(2, 10)) - ({n} if state == OBEYS else set()))

    def test_price_and_effect(self):
        for name, note in (("orders", 8), ("east", 9), ("immunity", 10)):
            ger = board(sel=9, r9=WAITS).click(f"btn_{name}")
            self.assertEqual((ger["r9"], ger["obey"], ger["agenda"], ger["note"]), (OBEYS, 55, 1, note))
            self.assertEqual(ger["seat_ost"], 52 if name == "immunity" else 60)
            debt = [(t["DHGE_s38_debt_change"], t["DHGE_s38_debt_reason"]) for k, t in ger.calls if k == "DHGE_s38_debt_effect"]
            self.assertEqual(debt, [(2, 14)] if name == "orders" else [])
            self.assertIn(f"DHGE_s38_promise_{name}", ger.flags)

    def test_each_promise_is_made_once_and_shared_with_the_cancel_order_window(self):
        for name in ("orders", "east", "immunity"):
            others = {"orders", "east", "immunity"} - {name}
            ger = board([f"promise_{name}"], sel=9, r9=WAITS)
            self.assertFalse(ger.enabled(f"btn_{name}"))
            self.assertTrue(all(ger.enabled(f"btn_{o}") for o in others))

    def test_only_a_command_that_waits_bargains(self):
        for state in STATES.values():
            self.assertEqual(board(sel=3, r3=state).enabled("btn_east"), state == WAITS)


class TestButtons(unittest.TestCase):
    ACTIONS = ("call", "officer", "orders", "east", "immunity")

    def test_a_grey_button_always_says_why(self):
        seen = {a: Counter() for a in self.ACTIONS}
        for open_, closed, sel, state, sent, agenda, calls, due, ringing, promised in itertools.product(
                (0, 1), (0, 1), (0, 4), range(4), (0, 1, 2), (0, 1), (0, 1), (19, 24), (0, 4), (0, 1)):
            flags = ["agenda_open"] * open_ + ["m2_closed"] * closed + [f"promise_{a}" for a in ("orders", "east", "immunity")] * promised
            ger = Germany(flags, sel=sel, sel_state=state, sel_sent=sent, agenda=agenda, calls=calls, due=due, call_to=ringing)
            for a in self.ACTIONS:
                why = ger.text(f"DHGE_s38_why_{a}")
                self.assertEqual(ger.enabled(f"btn_{a}"), why == "", (a, why, ger.vars, flags))
                seen[a][why] += 1
        for a, reasons in seen.items():
            self.assertEqual(set(reasons), {key for _t, key in defined_texts()[f"DHGE_s38_why_{a}"]})

    def test_the_board_is_read_only_before_the_agenda_and_after_the_count(self):
        for flags in ((), ("m2_closed",), ("agenda_open", "m2_closed")):
            ger = Germany(flags, sel=2, calls=2, agenda=2, sel_state=1)
            self.assertFalse(any(ger.enabled(b) for b in [f"row{n}" for n in range(2, 10)] + [f"btn_{a}" for a in self.ACTIONS]))

    def test_no_click_rolls_by_itself(self):
        def below(nodes):
            for n in nodes:
                yield n.key
                if isinstance(n.value, list):
                    yield from below(n.value)
        self.assertNotIn("random_list", set(below([window()])))

    def test_every_button_has_a_tooltip_and_the_chance_names(self):
        for lang in ("simp_chinese", "english"):
            for a in self.ACTIONS:
                self.assertIn(f"[This.DHGE_s38_why_{a}]", loc(lang)[f"DHGE_s38_btn_{a}_tt"])
            for a in ("call", "officer"):
                self.assertIn(f"[?DHGE_s38_sel_{a}|0]%", loc(lang)[f"DHGE_s38_odds_{a}_txt"])

    def test_the_category_belongs_to_the_player_of_the_plot(self):
        (cat,) = parsed(CATEGORY)
        self.assertEqual((child(cat, "scripted_gui"), child(cat, "visible_when_empty")), (window().key, "yes"))
        ger = Germany()
        self.assertFalse(ger.met(child(cat, "visible")))
        ger.globals.add("DHGE_s38_call_missed")
        self.assertTrue(ger.met(child(cat, "visible")) and ger.met(child(cat, "allowed")))
        ger.flags.add("DHGE_s38_table_open")  # 7 October: the conference table takes over
        self.assertFalse(ger.met(child(cat, "visible")) or ger.met(child(window(), "visible")))
        ger.flags.clear()
        ger.globals.add("DHGE_s38_plot_aborted")
        self.assertFalse(ger.met(child(cat, "visible")))


# ---------------------------------------------------------------------------------------------- texts and layout

class EnglishFont(check_mod._V660Font):
    """The font chain of core_chinese.gfx is only for Chinese."""

    def _find(self, rel):
        return None if rel.endswith("core_chinese.gfx") else super()._find(rel)


def fonts(lang: str, name: str):
    dh = DEFAULT_DH_DIR if DEFAULT_DH_DIR.is_dir() else check_mod.DEFAULT_STANDALONE_BASE_DIR
    kind = check_mod._V660Font if lang == "simp_chinese" else EnglishFont
    return kind([r for r in (MOD, dh, DEFAULT_GAME_DIR) if r.is_dir()], name)


@lru_cache(None)
def window_results(lang: str) -> list[str]:
    """Every outcome of a window of the night and of the week."""
    out = []
    for part, name in (("night", "DHGE_s38_last_result"), ("week", "DHGE_s38_week_result")):
        texts = next(n for n in parsed(f"common/scripted_localisation/DHGE_s38_{part}.txt") if n.key == "defined_text" and child(n, "name") == name)
        lines = dict(re.findall(r'^ ([\w.]+):0 "(.*)"$', (MOD / LOC.format(lang).replace("board", part)).read_text(encoding="utf-8-sig"), re.M))
        out += [re.sub(r"§.", "", lines[child(t, "localization_key")]) for t in texts.value if t.key == "text" and child(t, "localization_key") in lines]
    return out


class Page:
    """The texts of one language, written out with the widest thing each call can give."""

    def __init__(self, lang):
        self.lang = lang
        self.loc, self.font = loc(lang), fonts(lang, "hoi_16mbs")

    def write(self, text: str) -> str:
        text = re.sub(r"\$(\w+)\$", lambda m: self.loc[m[1]], text)
        text = re.sub(r"\[\?[^\]]*\]", "100", text)
        return re.sub(r"\[This\.(\w+)\]", lambda m: self.widest(m[1]), re.sub(r"§.", "", re.sub(r"£\w+", "■■", text)))

    def widest(self, name: str) -> str:
        if name == "DHGE_s38_last_result":
            return max(window_results(self.lang), key=self.font.width)
        return max((self.write(self.loc[k]) if k else "" for _t, k in defined_texts()[name]), key=self.font.width)


def boxes(node: Node, left=0, top=0):
    """Every element of the window with its place: kind, values, x, y, width, height, size of its parent."""
    size = child(node, "size")
    parent = (int(child(size, "width")), int(child(size, "height")))
    for n in node.value:
        if n.key not in ("containerWindowType", "buttonType", "instantTextBoxType"):
            continue
        at, box = child(n, "position"), child(n, "size")
        x, y = int(child(at, "x")), int(child(at, "y"))
        if n.key == "instantTextBoxType":
            w, h = int(child(n, "maxWidth")), int(child(n, "maxHeight"))
        else:
            w, h = (int(child(box, a) or child(box, b)) for a, b in (("width", "x"), ("height", "y")))
        yield n, left + x, top + y, w, h, x + w <= parent[0] and y + h <= parent[1] and x >= 0 and y >= 0
        if n.key == "containerWindowType":
            yield from boxes(n, left + x, top + y)


class TestStatusLine(unittest.TestCase):
    def test_the_newest_result_wins(self):
        ger = board(sel=5, dice=[1], at=19)
        self.assertEqual(ger.text("DHGE_s38_board_result"), "DHGE_s38_result_window")
        self.assertEqual(ger.click("btn_call").text("DHGE_s38_board_result"), "DHGE_s38_result_1")
        ger.vars[P + "at"] = 20
        self.assertEqual(ger.text("DHGE_s38_board_result"), "DHGE_s38_result_window")
        self.assertEqual(ger.click("btn_officer").text("DHGE_s38_board_result"), "DHGE_s38_result_7")

    def test_every_note_has_its_own_sentence(self):
        for note in range(1, 14):
            self.assertEqual(Germany(at=19, note_at=19, note=note).text("DHGE_s38_board_result"), f"DHGE_s38_result_{note}")

    def test_the_hint_only_names_what_can_still_be_done(self):
        for state, sent, due in itertools.product(range(4), range(3), (19, 23, 24, 25)):
            ger = board(sel=5, r5=state, sent_5=sent, due=due)
            hint = ger.text("DHGE_s38_board_hint")
            for lang in ("simp_chinese", "english"):
                text = loc(lang)[hint]
                self.assertEqual("[?DHGE_s38_sel_officer|0]" in text, ger.enabled("btn_officer"), (hint, state, sent, due))
                self.assertEqual("[?DHGE_s38_sel_call|0]" in text, ger.enabled("btn_call"), (hint, state, sent, due))
            self.assertEqual(hint == "DHGE_s38_hint_refuses_away", state == REFUSES and sent == 1)
            self.assertEqual(hint == "DHGE_s38_hint_refuses_end", state == REFUSES and (sent == 2 or sent == 0 and due > 23))


class TestLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = parsed(GUI)[0].value[0]
        cls.boxes = list(boxes(cls.window))

    def test_everything_is_inside(self):
        self.assertEqual(child(child(self.window, "size"), "width"), "496")
        self.assertEqual([child(n, "name") for n, *_xy, inside in self.boxes if not inside], [])

    def test_texts_beside_and_below_each_other_do_not_touch(self):
        texts = [(child(n, "name").strip('"'), x, y, w, h) for n, x, y, w, h, _i in self.boxes if n.key == "instantTextBoxType"]
        night = {"DHGE_s38_leak_txt", "DHGE_s38_weights_txt"}  # the two top strips are never shown together
        day = {"DHGE_s38_obey_txt", "DHGE_s38_credit_txt", "DHGE_s38_border_txt"}
        for (a, ax, ay, aw, ah), (b, bx, by, bw, bh) in itertools.combinations(texts, 2):
            if {a, b} & night and {a, b} & day:
                continue
            self.assertFalse(ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah, (a, b))

    @skip_unless_assets(game=True)   # measures with the real fonts
    def test_every_text_fits_its_box_in_both_languages(self):
        for lang in ("simp_chinese", "english"):
            page = Page(lang)
            for n, _x, _y, w, h, _i in self.boxes:
                if n.key == "instantTextBoxType":
                    key = child(n, "text").strip('"')
                    text = page.write(key if key.startswith("[") else page.loc[key])
                    font = fonts(lang, child(n, "font").strip('"'))
                    self.assertLessEqual(font.lines(text, w), max(1, h // font.pitch), (lang, child(n, "name"), font.width(text), w, text))
                elif n.key == "buttonType" and child(n, "buttonText"):
                    text = page.write(page.loc[child(n, "buttonText").strip('"')])
                    self.assertLessEqual(page.font.width(text), w - 8, (lang, text))

    def test_every_click_has_its_button_and_every_button_its_click(self):
        buttons = {child(n, "name").strip('"') for n, *_ in self.boxes if n.key == "buttonType"}
        clicks = {n.key.removesuffix("_click") for n in child(window(), "effects")}
        enabled = {n.key.removesuffix("_click_enabled") for n in child(window(), "triggers") if n.key.endswith("_click_enabled")}
        self.assertEqual(clicks, enabled)
        self.assertEqual(buttons - {f"DHGE_s38_row{n}_sel" for n in range(2, 10)}, clicks)

    def test_what_has_to_hide_is_no_container(self):
        """The engine draws a container whatever its _visible trigger says."""
        shown = {n.key.removesuffix("_visible"): n.value for n in child(window(), "triggers") if n.key.endswith("_visible")}
        loose = {child(n, "name").strip('"') for n in self.window.value if n.key in ("instantTextBoxType", "buttonType")}
        self.assertEqual(shown.keys() - loose, set())
        night, day = board(), board()
        night.globals.discard("DHGE_s38_coup_succeeded")
        for name in ("leak_txt", "weights_txt"):
            self.assertTrue(night.met(shown[P + name]) and not day.met(shown[P + name]), name)
        for name in ("obey_txt", "credit_txt", "border_txt", "purse_txt", "btn_call", "btn_officer", "btn_orders", "btn_east", "btn_immunity"):
            self.assertTrue(day.met(shown[P + name]) and not night.met(shown[P + name]), name)

    def test_the_marked_row_is_the_selected_one(self):
        triggers = {n.key: n.value for n in child(window(), "triggers")}
        for sel in range(2, 10):
            ger = board(sel=sel)
            self.assertEqual([n for n in range(2, 10) if ger.met(triggers[f"DHGE_s38_row{n}_sel_visible"])], [sel])


class TestTexts(unittest.TestCase):
    def test_both_languages_have_the_same_keys(self):
        self.assertEqual(list(loc("simp_chinese")), list(loc("english")))
        for lang in ("simp_chinese", "english"):
            raw = (MOD / LOC.format(lang)).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(len(loc(lang)), raw.count(b"\n") - 1)
        self.assertEqual([k for k, v in loc("english").items() if re.search(r"[㐀-鿿　-〿＀-￯]", v)], [])

    def test_every_call_and_key_in_a_text_exists(self):
        for lang in ("simp_chinese", "english"):
            for key, value in loc(lang).items():
                for name in re.findall(r"\[This\.(\w+)\]", value):
                    self.assertTrue(name in defined_texts() or name == "DHGE_s38_last_result", (key, name))
                for name in re.findall(r"\$(\w+)\$", value):
                    self.assertIn(name, loc(lang), key)
        keys = {k for entries in defined_texts().values() for _t, k in entries if k}
        for n, *_ in boxes(parsed(GUI)[0].value[0]):
            for field in ("text", "buttonText", "pdx_tooltip"):
                value = (child(n, field) or "").strip('"')
                name = re.fullmatch(r"\[This\.(\w+)\]", value)
                if name:
                    self.assertIn(name[1], defined_texts())
                elif value:
                    keys.add(value)
        self.assertEqual(keys - loc("english").keys(), set())
        self.assertEqual({k for k in ("DHGE_s38_board_cat", "DHGE_s38_board_cat_desc")} - loc("english").keys(), set())

    def test_no_tooltip_of_the_board_refers_to_another_key(self):
        """$KEY$ is shown as it is written in the tooltips of a scripted window."""
        tips = {child(n, "pdx_tooltip").strip('"') for n, *_ in boxes(parsed(GUI)[0].value[0]) if child(n, "pdx_tooltip")}
        for lang in ("simp_chinese", "english"):
            self.assertEqual([k for k in sorted(tips) if "$" in loc(lang)[k]], [], lang)

    def test_the_new_government_keeps_the_name_of_the_country(self):
        """GER_military_dictatorship is a focus of the base game and would become the name of the country."""
        for lang in ("simp_chinese", "english"):
            names = [(MOD / f"localisation/{lang}/{sub}countries_l_{lang}.yml").read_text(encoding="utf-8-sig") for sub in ("", "replace/")]
            for end in ("", "_DEF"):
                usual = re.search(rf'^ GER_authoritarian{end}: "(.*)"$', names[0], re.M)[1]
                self.assertIn(f' GER_military_dictatorship{end}: "{usual}"', names[1], lang)

    def test_the_languages_show_the_same_numbers(self):
        for key, value in loc("simp_chinese").items():
            shown = [sorted(re.findall(r"\[[^\]]*\]|£\w+|\$\w+\$", v)) for v in (value, loc("english")[key])]
            self.assertEqual(*shown, key)

    @unittest.skipUnless(NIGHT.is_file(), "the approved text is not part of a release checkout")
    def test_the_answers_are_the_approved_words(self):
        page = next(e for e in json.loads(NIGHT.read_text(encoding="utf-8"))["events"] if e["id"] == ".16r")
        found = 0
        for part in page["body"]:
            m = re.match(r"r([2-9])=='(\w+)'", part["if"])
            if not m:
                continue
            n = int(m[1])
            flags = {"outcome_killed", "after_admit"} if "outcome=='killed'" in part["if"] and "!(" not in part["if"] else set()
            flags |= {"goring_yes"} if "goring=='yes'" in part["if"] else set()
            ger = Germany(flags, **{f"r{n}": STATES[m[2]]})
            says = loc("simp_chinese")[ger.text(f"DHGE_s38_r{n}_says")]
            head, words = part["text"].split("）：", 1)
            self.assertEqual(says, f"{head.rpartition('（')[2]}：{words}")
            found += 1
        self.assertEqual(found, 28)

    def test_the_night_line_shows_the_weights_of_the_roll(self):
        for leak, alive, killed, escaped in itertools.product((20, 39, 40, 55), (0, 5, 20, 25, 26, 45, 78), (4, 5, 30, 60), (0, 5, 6, 25)):
            ger = Germany(leak=leak, w_alive=alive, w_killed=killed, w_escaped=escaped)
            moved = 20 if leak > 39 else 0
            for name, value, want in (("alive", alive, alive - moved), ("killed", killed, killed), ("escaped", escaped, escaped + moved)):
                text = re.sub(r"§.", "", loc("english")[ger.text(f"DHGE_s38_weight_{name}")]).replace(f"[?DHGE_s38_w_{name}|0]", str(value))
                self.assertEqual(sum(map(int, re.findall(r"^\d+|[+-]\d+", text))), max(5, want), (text, leak, value))


class TestTree(unittest.TestCase):
    """The first two focuses belong to the teleprinter room; test_v650_start1938_focus.py covers the rest of the tree."""

    MINE = ("root", "one_order")

    @classmethod
    def setUpClass(cls):
        cls.tree = parsed(TREE)[0]
        cls.focuses = {child(n, "id").removeprefix("DHGE_GER_s38_"): n for n in cls.tree.value if n.key == "focus"}

    def test_nobody_gets_it_by_himself(self):
        self.assertEqual(child(self.tree, "id"), "DHGE_GER_sep38")
        self.assertEqual((child(self.tree, "default"), child(child(self.tree, "country"), "factor")), ("no", "0"))
        self.assertEqual(sum("DHGE_GER_sep38" in p.read_text(encoding="utf-8-sig") for p in (MOD / "common/national_focus").glob("*.txt")), 1)

    def test_only_one_order_can_be_chosen_after_the_root(self):
        self.assertEqual(tuple(self.focuses)[:2], self.MINE)
        self.assertEqual(child(self.focuses["one_order"], "cost"), "3")
        self.assertIsNone(child(self.focuses["one_order"], "available"))
        after = {name for name, n in self.focuses.items() if child(n, "prerequisite") and any(
            strip_quotes(f.value) == "DHGE_GER_s38_root" for p in n.value if p.key == "prerequisite" for f in p.value)}
        self.assertEqual(after, {"one_order"})

    def test_one_order_gives_calls_or_obedience(self):
        reward = child(self.focuses["one_order"], "completion_reward")
        for flags, calls, obey in (((), 2, 50), (("m2_closed",), 0, 55)):
            ger = Germany(flags, obey=50).run(reward)
            self.assertEqual((ger["calls"], ger["obey"]), (calls, obey))
            self.assertIn("DHGE_s38_refresh_effect", [k for k, _t in ger.calls])

    def test_texts(self):
        for lang in ("simp_chinese", "english"):
            font = fonts(lang, "hoi_16mbs")
            for name in self.MINE:
                self.assertIn(f"DHGE_GER_s38_{name}_desc", loc(lang))
                self.assertLessEqual(font.lines(loc(lang)[f"DHGE_GER_s38_{name}"], check_mod.V660_FOCUS_NAME_PLATE_PX), 2)
                tips = {strip_quotes(n.value) for n in walk_nodes([self.focuses[name]]) if n.key == "custom_effect_tooltip"}
                self.assertTrue(tips)
                self.assertEqual(tips - loc(lang).keys(), set())
            self.assertEqual({key for key in loc(lang) if key.startswith("DHGE_GER_s38_") and not key.endswith("_tt")},
                             {f"DHGE_GER_s38_{name}{end}" for name in self.focuses for end in ("", "_desc")} & loc(lang).keys())

    def test_the_generals_have_the_names_of_the_list_of_commanders(self):
        for path in (MOD / "localisation/simp_chinese").glob("DHGE_s38_*.yml"):
            if path.name.split("_")[2] in ("board", "crisis", "ending", "table"):  # night, week and border follow their own data
                self.assertNotRegex(path.read_text(encoding="utf-8-sig"), "莱布|李斯特", path.name)

    def test_the_lists_belong_to_those_who_wrote_them(self):
        for lang, names in (("simp_chinese", "哈尔德、沙赫特、格德勒"), ("english", "Halder, Schacht and Goerdeler")):
            self.assertIn(names, loc(lang)["DHGE_GER_s38_cabinet_desc"])

    def test_layout_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "mod" / TREE
            target.parent.mkdir(parents=True)
            target.write_bytes((MOD / TREE).read_bytes())
            for check in (check_mod.check_focus_layout_guard, check_mod.check_continuous_focus_box, check_mod.check_focus_density_budget_guard):
                self.assertEqual(check(Path(tmp) / "mod"), [], check.__name__)


if __name__ == "__main__":
    unittest.main()
