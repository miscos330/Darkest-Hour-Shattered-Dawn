"""The conference table of the 1938 plot: its window, its command buttons, its decisions, and every text in them."""

from __future__ import annotations

import itertools
import random
import re
import unittest
from functools import lru_cache

from tools import test_v650_start1938_board as board
from tools._paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR, skip_unless_assets
from tools.pdx_parser import Node, parse_file
from tools.test_v650_start1938_board import MOD, OBEYS, REFUSES, BLANK, WAITS, P, boxes, child, fonts, parsed

EFFECTS = "common/scripted_effects/DHGE_s38_table_ui_effects.txt"
SGUI = "common/scripted_guis/DHGE_s38_table_gui.txt"
GUI = "interface/DHGE_s38_table.gui"
TEXTS = "common/scripted_localisation/DHGE_s38_table_ui.txt"
DECISIONS = "common/decisions/DHGE_s38_table_decisions.txt"
CATEGORY = "common/decisions/categories/DHGE_s38_table_cat.txt"
DICE = "events/DHGE_s38_ger_table_dice.txt"
MODIFIER = "common/dynamic_modifiers/DHGE_s38_table.txt"
OWN = [EFFECTS, "common/scripted_triggers/DHGE_s38_table_ui_triggers.txt", SGUI, GUI, TEXTS, DECISIONS, CATEGORY, DICE, MODIFIER]
LOC = "localisation/{0}/DHGE_s38_table_ui_l_{0}.yml"
LANGS = ("simp_chinese", "english")
BUTTONS = ("officer", "replace", "cut", "orders", "east", "immunity")
AGENDA = "DHGE_s38_agenda_cost"


@lru_cache(None)
def named(folder: str) -> dict[str, list[list[Node]]]:
    """Every scripted trigger or effect of the 1938 start, with all its definitions."""
    out: dict[str, list[list[Node]]] = {}
    for file in sorted((MOD / "common" / folder).glob("DHGE_s38_*.txt")):
        for n in parse_file(file):
            out.setdefault(n.key, []).append(n.value)
    return out


@lru_cache(None)
def all_texts() -> dict[str, list[tuple[list[Node], str]]]:
    out = {}
    for file in sorted((MOD / "common/scripted_localisation").glob("DHGE_s38_*.txt")):
        for n in parse_file(file):
            out[child(n, "name")] = [(child(t, "trigger") or [], child(t, "localization_key").strip('"')) for t in n.value if t.key == "text"]
    return out


def read_loc(path) -> dict[str, str]:
    raw = path.read_text(encoding="utf-8-sig")
    return {m[1]: m[2].replace('\\"', '"') for m in re.finditer(r'^ (\w[\w.]*):\d "(.*)"$', raw, re.M)}


@lru_cache(None)
def loc(lang: str) -> dict[str, str]:
    out = {}
    for file in sorted((MOD / f"localisation/{lang}").glob("DHGE_s38_*.yml")):
        out |= read_loc(file)
    return out


@lru_cache(None)
def own_loc(lang: str) -> dict[str, str]:
    return read_loc(MOD / LOC.format(lang))


@lru_cache(None)
def own_texts() -> list[str]:
    return [child(n, "name") for n in parsed(TEXTS)]


@lru_cache(None)
def own_effects() -> dict[str, list[Node]]:
    return {n.key: n.value for n in parsed(EFFECTS)}


@lru_cache(None)
def decisions() -> dict[str, list[Node]]:
    return {n.key: n.value for n in parsed(DECISIONS)[0].value}


class Table(board.Germany):
    """Germany at the table. It reads the scripted triggers of every part; effects of the other parts are only noted."""

    def __init__(self, flags=(), dice=(), **numbers):
        super().__init__(flags, dice, **numbers)
        self.war = False
        self.focuses, self.ideas, self.missions = set(), set(), set()
        self.shorter: dict[str, int] = {}

    def one(self, n: Node) -> bool:
        if n.key == "AND":
            return self.met(n.value)
        if n.key in ("DHGE_s38_plot_line", "original_tag", "is_ai"):
            return super().one(n)
        if n.key in named("scripted_triggers"):
            return self.met(named("scripted_triggers")[n.key][0]) == (n.value == "yes")
        if n.key == "has_country_flag" and not isinstance(n.value, str):
            return child(n, "flag") in self.flags
        if n.key == "country_exists":
            return True
        if n.key == "CZE":   # another country: only that it is there and nobody's puppet
            return True
        if n.key == "has_war_with":
            return self.war
        if n.key == "has_completed_focus":
            return n.value in self.focuses
        if n.key == "has_active_mission":
            return n.value in self.missions
        if n.key == "has_idea":
            return n.value in self.ideas
        if n.key == "custom_trigger_tooltip":
            return self.met([c for c in n.value if c.key != "tooltip"])
        return super().one(n)

    def do(self, n: Node) -> None:
        if n.key in own_effects():
            self.run(own_effects()[n.key])
        elif n.key in board.effects():
            self.run(board.effects()[n.key])
        elif n.key in ("add_ideas", "remove_ideas"):
            (self.ideas.add if n.key == "add_ideas" else self.ideas.discard)(n.value)
        elif n.key == "swap_ideas":
            assert child(n, "remove_idea") in self.ideas, f"{child(n, 'remove_idea')} is not there"
            self.ideas.discard(child(n, "remove_idea"))
            self.ideas.add(child(n, "add_idea"))
        elif n.key == "add_timed_idea":
            self.ideas.add(child(n, "idea"))
        elif n.key == "country_event" and not isinstance(n.value, str) and child(n, "days"):
            self.later.append((child(n, "id"), int(child(n, "days")) * 24))
        elif n.key == "add_days_mission_timeout":
            self.shorter[child(n, "mission")] = int(child(n, "days"))
        elif n.key.isdigit():
            self.calls.append((n.key, {}))
        elif n.key in named("scripted_effects") or re.fullmatch(r"DHGE_s38_\w+_effect", n.key):
            self.calls.append((n.key, dict(self.temp)))
        else:
            super().do(n)

    def text(self, name: str) -> str:
        return next(key for trigger, key in all_texts()[name] if self.met(trigger))

    def enabled(self, button: str) -> bool:
        return self.met(child(child(parsed(SGUI)[0].value[0], "triggers"), f"{P}t_btn_{button}_click_enabled"))

    def click(self, button: str) -> "Table":
        assert self.enabled(button), f"{button} is grey"
        return self.run(child(child(parsed(SGUI)[0].value[0], "effects"), f"{P}t_btn_{button}_click"))

    def visible(self, decision: str) -> bool:
        return self.met(child(decisions()[P + "d_" + decision], "visible"))

    def offered(self, decision: str) -> bool:
        d = decisions()[P + "d_" + decision]
        return self.visible(decision) and self.met(child(d, "available") or []) and self.met(child(d, "custom_cost_trigger") or [])

    def take(self, decision: str) -> "Table":
        assert self.offered(decision), f"{decision} is not offered"
        return self.run(child(decisions()[P + "d_" + decision], "complete_effect"))

    def called(self) -> list[str]:
        return [name for name, _t in self.calls]


def table(flags=(), sel=0, **numbers) -> Table:
    """14 October, a quiet day at the table."""
    base = {"obey": 50, "credit": 45, "border": 40, "agenda": 2, "day": 16, "left": 74, "page": 1, "at": 25, "sel": sel,
            "seat_gs": 55, "seat_wk3": 60, "seat_ost": 60, "seat_civ": 45, "r1": OBEYS, "m10_days": 30, "due": 60} | numbers
    ger = Table(("table_open", *flags), **base)
    ger.vars[P + "sel_state"] = ger[f"r{sel}"]
    ger.vars[P + "sel_sent"] = ger[f"sent_{sel}"]
    ger.globals = {"DHGE_s38_call_missed", "DHGE_s38_coup_succeeded"}
    return ger


class TestButtons(unittest.TestCase):
    def states(self):
        """Every mix of what the six buttons ask about, and some thousand random ones on top."""
        dice = random.Random(38)
        for _ in range(1500):
            sel = dice.choice((0, 1, 2, 5, 9))
            state = dice.choice((BLANK, WAITS, OBEYS, REFUSES))
            flags = [f for f in ("outcome_killed", "replaced", "promise_orders", "promise_east", "promise_immunity") if dice.random() < .3]
            numbers = {f"r{sel}": state, f"sent_{sel}": dice.choice((0, 0, 1, 2)), "day": dice.choice((10, 27, 28, 40)),
                       "agenda": dice.randrange(3), "seat_gs": dice.choice((39, 40)), "m10_days": dice.choice((9, 10, 25)),
                       "replace_cmd": dice.choice((0, 0, sel, 3)), f"cut_{sel}": dice.randrange(3), f"cut_due_{sel}": dice.choice((0, 0, 30))}
            if sel > 1 and state == REFUSES and dice.random() < .7:
                flags += ["m10_on", f"mutiny_{sel}"] + (["no_promise_%d" % sel] if dice.random() < .3 else [])
            yield table(flags, sel, **numbers)

    def test_a_grey_button_always_says_why_and_a_live_one_never(self):
        seen = set()
        for ger in self.states():
            for b in BUTTONS:
                why = ger.text(f"{P}t_why_{b}")
                self.assertEqual(why == "", ger.enabled(b), (b, why, ger.vars, ger.flags))
                seen.add(why)
        whys = {k for name in own_texts() if name.startswith(P + "t_why_") and name != P + "t_why_tab2" for _t, k in all_texts()[name]}
        self.assertEqual(whys - seen, set(), "reasons that no state gives")

    def test_the_hint_promises_only_what_the_buttons_do(self):
        for ger in self.states():
            ger.vars[P + "agenda"] = 2
            ger.flags -= {P + "promise_orders", P + "promise_east", P + "promise_immunity"}
            text = page("simp_chinese").chosen(ger, "[This.DHGE_s38_t_hint]")
            self.assertEqual("一定成" in text, any(map(ger.enabled, ("orders", "east", "immunity"))), (text, ger.vars, ger.flags))
            self.assertEqual("换掉他" in text, ger.enabled("replace"), text)
            self.assertEqual("断补给" in text, ger.enabled("cut"), text)
            self.assertEqual("派军官" in text, ger.enabled("officer"), text)

    def test_a_promise_after_his_death_costs_a_mutineer_two_points(self):
        for flags, left in ((("m10_on", "mutiny_5"), 1), (("m10_on", "mutiny_5", "outcome_killed"), 0)):
            ger = table(flags, 5, r5=REFUSES).click("immunity")
            self.assertEqual((ger["agenda"], ger["r5"]), (left, OBEYS))
            self.assertIn(P + "promise_immunity", ger.flags)
        self.assertEqual(table(("outcome_killed",), 5, r5=WAITS).click("immunity")["agenda"], 1)

    def test_a_blank_receipt_can_be_bargained_for(self):
        self.assertEqual(table((), 5, r5=BLANK).click("east")["r5"], OBEYS)

    def test_the_officer_leaves_from_the_table(self):
        ger = table((), 5, r5=WAITS).click("officer")
        self.assertEqual((ger["agenda"], ger["sent_5"], len(ger.later)), (1, 1, 1))

    def test_the_steps_against_a_mutiny_belong_to_the_mutiny_file(self):
        for button, call in (("replace", "d_replace_effect"), ("cut", "d_cut_effect")):
            ger = table(("m10_on", "mutiny_5"), 5, r5=REFUSES, mut_note=2, hunt_note=1).click(button)
            self.assertIn(P + call, ger.called())
            self.assertEqual((ger["agenda"], ger["mut_note"], ger["hunt_note"], ger["t_note_cmd"]), (2, 0, 0, 5))

    def test_every_click_asks_again(self):
        """The window redraws a moment after a click, so a second one can still arrive."""
        for b in BUTTONS:
            ger = table((), 5, r5=OBEYS, agenda=0)
            before = dict(ger.vars)
            ger.run(child(child(parsed(SGUI)[0].value[0], "effects"), f"{P}t_btn_{b}_click"))
            self.assertEqual((ger.vars, ger.called()), (before, []), b)


class TestDecisions(unittest.TestCase):
    def test_there_are_fourteen_and_every_one_can_be_reached(self):
        self.assertEqual(len(decisions()), 14)
        ready = {
            "munich_go": table(("m9_on",), m9_end=40), "isolate_barracks": table(ss_stage=1), "hunt_goring": table(gor_stage=2),
            "close_gau": table(), "recall_corps": table(), "reopen_talks": table(offer=3), "return_shop": table(),
            "retain_official": table(), "works_council": table(("cabinet_formed", "cabinet_schacht")), "foreign_press": table(),
            "tighten": table(("m11_open",)), "oath_again": table(("caretaker",), day=100), "switch_course": table(("caretaker", "route_military"), day=100),
            "extra_point": table()}
        ready["return_shop"].focuses.add("DHGE_GER_s38_suspend")
        self.assertEqual({P + "d_" + k for k in ready}, set(decisions()))
        for name, ger in ready.items():
            self.assertTrue(ger.offered(name), name)
            ger.take(name)

    def test_only_the_player_sees_them(self):
        for name, d in decisions().items():
            self.assertEqual(child(child(d, "allowed"), "original_tag"), "GER", name)
            self.assertEqual(child(child(d, "visible"), "is_ai"), "no", name)
            self.assertEqual(child(child(d, "ai_will_do"), "factor"), "0", name)

    def test_a_shown_price_is_paid_once(self):
        for name, d in decisions().items():
            body = child(child(d, "complete_effect"), "hidden_effect")
            pays = sum(n.key == P + "table_pay_effect" for n in body)
            self.assertEqual(pays, int(child(d, "custom_cost_text") == AGENDA), name)
        free = {n for n, d in decisions().items() if child(d, "custom_cost_text") != AGENDA}
        self.assertEqual(free, {P + "d_retain_official", P + "d_tighten", P + "d_extra_point"})
        self.assertEqual(child(decisions()[P + "d_extra_point"], "cost"), "60")

    def test_rows_and_the_part_they_belong_to_ask_the_same(self):
        dice = random.Random(9)
        for _ in range(500):
            ger = table([f for f in ("m9_on", "m11_open") if dice.random() < .7], m9_due=dice.choice((0, 20)), m9_tries=dice.randrange(3), m9_next=dice.choice((0, 18)),
                        m9_end=dice.choice((16, 40)), hunt_due=dice.choice((0, 20)), gor_stage=dice.randrange(4), day=dice.choice((16, 70, 78, 79, 85)))
            for name, trigger in (("munich_go", "can_munich"), ("hunt_goring", "can_hunt")):
                self.assertEqual(ger.offered(name), ger.met(parse(f"DHGE_s38_{trigger}_trigger = yes")), (name, ger.vars, ger.flags))

    def test_four_party_offices(self):
        ger = table(obey=60, agenda=9)
        states = []
        for n in range(1, 5):
            ger.take("close_gau")
            states.append(ger.called()[-1] if ger.called()[-1].isdigit() else next(c for c in reversed(ger.called()) if c.isdigit()))
            self.assertEqual((ger["gau_shut"], ger["t_note"]), (n, 20 + n))
        self.assertEqual(states, ["54", "65", "66", "52"])
        self.assertFalse(ger.visible("close_gau"))
        self.assertTrue(table(obey=45).offered("close_gau"))
        self.assertFalse(table(obey=44).offered("close_gau"))
        self.assertFalse(table(obey=49, a_26=3).offered("close_gau"))
        self.assertTrue(table(obey=50, a_26=3).offered("close_gau"))
        self.assertFalse(table(obey=60, day=42).visible("close_gau"))
        for flags, said in (((), False), (("after_seal",), True)):
            for lang, words in (("simp_chinese", "查封一处就够"), ("english", "one office is enough")):
                self.assertEqual(words in page(lang).chosen(table(flags), loc(lang)[P + "d_close_gau_tt"]), said)

    def test_five_officials(self):
        ger = table(seat_ost=100)
        for n in range(1, 6):
            ger.take("retain_official")
            self.assertEqual((ger["retained"], ger["seat_ost"], ger["t_note"], len(ger.ideas)), (n, 100 - 5 * n, 30 + n, 1))
            names = [page(lang).chosen(ger, "[This.DHGE_s38_retained_names]") for lang in LANGS]
            self.assertEqual((names[0].count("、"), names[1].count(",")), (n - 1, n - 1))
        self.assertEqual(ger["agenda"], 2)
        self.assertFalse(ger.visible("retain_official"))
        self.assertFalse(table(("ost_left",)).visible("retain_official"))
        self.assertEqual(table().text("DHGE_s38_retained_names"), "")

    def test_the_shop_is_given_back_once_and_the_buyer_comes_three_days_later(self):
        ger = table()
        self.assertFalse(ger.visible("return_shop"))
        ger.focuses.add("DHGE_GER_s38_suspend")
        ger.take("return_shop")
        self.assertFalse(ger.visible("return_shop"))
        self.assertEqual(ger.later, [("DHGE_s38_ger.950", 72)])
        debt = next(t for name, t in ger.calls if name == "DHGE_s38_debt_effect")
        self.assertEqual((debt["DHGE_s38_debt_change"], debt["DHGE_s38_debt_reason"]), (1, 13))
        ger.run(child(next(n for n in parsed(DICE) if n.key == "country_event"), "immediate"))
        self.assertIn("DHGE_s38_want_83", ger.flags)
        self.assertEqual(ger.called()[-1], "DHGE_s38_table_advance_effect")

    def test_the_press_gives_credit_and_brings_the_lie_out_earlier(self):
        ger = table().take("foreign_press")
        gain = next(t for name, t in ger.calls if name == "DHGE_s38_credit_up_effect")
        self.assertEqual(gain["DHGE_s38_credit_change"], 3)
        self.assertEqual(ger["lie_short"], 0)
        lie = table(("word_ss",))
        lie.missions.add("DHGE_s38_m_lie_expires")
        self.assertEqual(lie.take("foreign_press")["lie_short"], 7)
        self.assertEqual(lie.shorter, {"DHGE_s38_m_lie_expires": -7})
        self.assertFalse(table(credit_gain=40).offered("foreign_press"))
        self.assertEqual(table().text("DHGE_s38_press_lie"), "")
        self.assertNotEqual(table(("word_ss",)).text("DHGE_s38_press_lie"), "")

    def test_the_council_sits_once_at_a_time_and_ends_the_strike(self):
        ger = table(("cabinet_formed", "cabinet_goerdeler"))
        ger.ideas.add("DHGE_s38_unpaid_wages")
        ger.take("works_council")
        self.assertEqual(ger.ideas, {"DHGE_s38_works_council"})
        self.assertFalse(ger.offered("works_council"))
        self.assertFalse(table(("cabinet_formed", "cabinet_halder")).visible("works_council"))

    def test_the_barracks_once_a_week(self):
        ger = table(ss_stage=2).take("isolate_barracks")
        self.assertFalse(ger.met(parse("DHGE_s38_ss_up_trigger = yes")))
        self.assertFalse(ger.offered("isolate_barracks"))
        self.assertFalse(table(ss_stage=0).visible("isolate_barracks"))
        self.assertFalse(table(ss_stage=4).offered("isolate_barracks"))

    def test_an_extra_evening_costs_political_power(self):
        self.assertEqual(table(agenda=0).take("extra_point")["agenda"], 1)

    def test_nothing_military_is_recalled_during_the_war(self):
        ger = table()
        ger.war = True
        self.assertFalse(ger.visible("recall_corps"))
        self.assertFalse(table(border=0).offered("recall_corps"))

    def test_icons_and_ideas_exist(self):
        known = set()
        for root in (MOD, DEFAULT_DH_DIR, DEFAULT_GAME_DIR):
            for file in (root / "interface").glob("*.gfx") if (root / "interface").is_dir() else ():
                known |= set(re.findall(r'name\s*=\s*"?([\w.]+)', file.read_text(encoding="utf-8-sig", errors="replace")))
        if not (DEFAULT_GAME_DIR / "interface").is_dir():
            self.skipTest("no game files")
        for name, d in decisions().items():
            icon = child(d, "icon")
            self.assertTrue({f"GFX_decision_{icon}", icon} & known, (name, icon))
        for icon in (child(parsed(CATEGORY)[0], "icon"), child(parsed(MODIFIER)[0], "icon")):
            self.assertIn(icon, known)
        sprites = {m for m in re.findall(r'(?:spriteType|quadTextureSprite)\s*=\s*"?(\w+)', (MOD / GUI).read_text(encoding="utf-8"))}
        self.assertEqual(sprites - known, set())
        ideas = (MOD / "common/ideas/DHGE_s38_table_ideas.txt").read_text(encoding="utf-8")
        for idea in set(re.findall(r"DHGE_s38_(?:retained_officials\w*|works_council|unpaid_wages)\b", (MOD / EFFECTS).read_text(encoding="utf-8"))):
            self.assertRegex(ideas, rf"(?m)^\t\t{idea} = {{", idea)

    def test_the_category_is_there_while_the_table_stands(self):
        cat = parsed(CATEGORY)[0]
        self.assertEqual((child(cat, "scripted_gui"), child(cat, "visible_when_empty")), ("DHGE_s38_table_ui", "yes"))
        seen = child(cat, "visible")
        self.assertTrue(table().met(seen))
        self.assertFalse(table(("table_closed",)).met(seen))
        aborted = table()
        aborted.globals.add("DHGE_s38_plot_aborted")
        self.assertFalse(aborted.met(seen))
        early = table()
        early.flags.clear()
        self.assertFalse(early.met(seen))
        room = parsed(board.CATEGORY)[0]
        self.assertFalse(table().met(child(room, "visible")), "the teleprinter room closes when the table opens")


def parse(text: str) -> list[Node]:
    from tools.pdx_parser import parse_text
    return parse_text(text)


class Page:
    """Texts of one language. widest: the longest thing every call can give. chosen: what one game state gives."""

    def __init__(self, lang):
        self.lang, self.loc = lang, loc(lang)
        self.font = fonts(lang, "hoi_16mbs") if (DEFAULT_GAME_DIR / "interface").is_dir() else None

    def plain(self, text: str, call, number) -> str:
        text = re.sub(r"\$(\w+)\$", lambda m: self.loc[m[1]], text)
        text = re.sub(r"\[\?([^\]|]*)[^\]]*\]", lambda m: number(m[1]), text)
        text = re.sub(r"§.", "", re.sub(r"£\w+", "■■", text))
        return re.sub(r"\[(?:This|Root)\.(\w+)\]", lambda m: call(m[1]), text)

    def write(self, text: str) -> str:
        return self.plain(text, self.widest, lambda v: "3" if "meetings" in v else "88" if re.search("agenda|_left|day|need", v) else "100")

    @lru_cache(None)
    def widest(self, name: str) -> str:
        return max((self.write(self.loc[k]) if k else "" for _t, k in all_texts()[name]), key=self.font.width)

    def chosen(self, ger: Table, text: str) -> str:
        def call(name):
            key = ger.text(name)
            return self.chosen(ger, self.loc[key]) if key else ""
        return self.plain(text, call, lambda v: str(int(ger.number(v))))


@lru_cache(None)
def page(lang: str) -> Page:
    return Page(lang)


class TestLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = parsed(GUI)[0].value[0]
        cls.boxes = list(boxes(cls.window))
        cls.triggers = child(parsed(SGUI)[0].value[0], "triggers")
        cls.shown = {n.key.removesuffix("_visible"): n.value for n in cls.triggers if n.key.endswith("_visible")}

    @staticmethod
    def name(n):
        return child(n, "name").strip('"')

    def on(self, page):
        """What a player sees on that page."""
        ger = table((), 5, page=page, day=70, r5=WAITS)
        return [b for b in self.boxes if self.name(b[0]) not in self.shown or ger.met(self.shown[self.name(b[0])])]

    def test_everything_is_inside(self):
        self.assertEqual(child(child(self.window, "size"), "width"), "496")
        self.assertEqual([self.name(n) for n, *_xy, inside in self.boxes if not inside], [])

    def test_texts_of_one_page_do_not_touch(self):
        for page in (1, 2):
            # A line is 18 high; the box of a single line has two more to spare.
            texts = [(self.name(n), x, y, w, h - 2) for n, x, y, w, h, _i in self.on(page) if n.key == "instantTextBoxType"]
            for (a, ax, ay, aw, ah), (b, bx, by, bw, bh) in itertools.combinations(texts, 2):
                self.assertFalse(ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah, (page, a, b))

    def test_buttons_of_one_page_do_not_touch(self):
        for page in (1, 2):
            keys = [(self.name(n), x, y, w, h) for n, x, y, w, h, _i in self.on(page) if n.key == "buttonType" and not self.name(n).endswith("_sel")]
            for (a, ax, ay, aw, ah), (b, bx, by, bw, bh) in itertools.combinations(keys, 2):
                self.assertFalse(ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah, (page, a, b))

    def test_each_page_shows_its_own_half(self):
        one, two = ({self.name(b[0]) for b in self.on(p)} for p in (1, 2))
        first = {f"{P}t_btn_{b}" for b in BUTTONS} | {P + "t_hint", P + "t_last"} | {f"{P}t_c{n}_txt" for n in range(2, 10)}
        second = {f"{P}t_end{n}" for n in (1, 2, 3)}
        self.assertEqual((first - one, first & two), (set(), set()))
        self.assertEqual((second - two, second & one), (set(), set()))

    def test_what_has_to_hide_is_no_container(self):
        loose = {self.name(n) for n in self.window.value if n.key != "containerWindowType" and isinstance(n.value, list) and child(n, "name")}
        self.assertEqual(self.shown.keys() - loose, set())

    def test_every_click_has_its_button(self):
        buttons = {self.name(n) for n, *_ in self.boxes if n.key == "buttonType"}
        clicks = {n.key.removesuffix("_click") for n in child(parsed(SGUI)[0].value[0], "effects")}
        self.assertEqual(clicks - buttons, set())
        enabled = {n.key.removesuffix("_click_enabled") for n in self.triggers if n.key.endswith("_click_enabled")}
        self.assertEqual(enabled - buttons, set())

    def test_the_second_page_opens_on_day_sixty(self):
        gate = child(self.triggers, P + "t_tab2_click_enabled")
        for day, opens in ((59, False), (60, True)):
            ger = table(day=day)
            self.assertEqual(ger.met(gate), opens)
            self.assertEqual(ger.text(P + "t_why_tab2") == "", opens)

    @skip_unless_assets(game=True)   # measures with the real fonts
    def test_every_branch_fits_its_box_in_both_languages(self):
        wrong = []
        for lang in LANGS:
            here = page(lang)
            for n, _x, _y, w, h, _i in self.boxes:
                if n.key == "instantTextBoxType":
                    key, font = child(n, "text").strip('"'), fonts(lang, child(n, "font").strip('"'))
                    whole = re.fullmatch(r"\[This\.(\w+)\]", key)
                    branches = [here.write(here.loc[k]) for _t, k in all_texts()[whole[1]] if k] if whole else [here.write(here.loc[key])]
                    wrong += [(lang, self.name(n), font.width(t), w, t) for t in branches if font.lines(t, w) > max(1, h // font.pitch)]
                elif n.key == "buttonType" and child(n, "buttonText"):
                    text = here.write(here.loc[child(n, "buttonText").strip('"')])
                    if here.font.width(text) > w - 8:
                        wrong.append((lang, self.name(n), here.font.width(text), w - 8, text))
        self.assertEqual(wrong, [])


class TestTexts(unittest.TestCase):
    def test_both_languages_have_the_same_keys_and_a_mark_at_the_start(self):
        self.assertEqual(list(own_loc(LANGS[0])), list(own_loc(LANGS[1])))
        for lang in LANGS:
            raw = (MOD / LOC.format(lang)).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbfl_" + lang.encode()))
            self.assertEqual(raw.count(b"\n") - 1, len(own_loc(lang)))
        for rel in OWN:
            self.assertFalse((MOD / rel).read_bytes().startswith(b"\xef\xbb\xbf"), rel)

    def test_the_languages_show_the_same_calls(self):
        for key, zh in own_loc(LANGS[0]).items():
            en = own_loc(LANGS[1])[key]
            for pattern in (r"\[[^\]]*\]", r"§[A-Za-z!]"):
                self.assertEqual(sorted(re.findall(pattern, zh)), sorted(re.findall(pattern, en)), key)

    def test_the_languages_name_the_same_numbers(self):
        for key, zh in own_loc(LANGS[0]).items():
            found = [sorted(re.findall(r"(?<![\w.])[+-]\d+%?|\d+%", re.sub(r"\[[^\]]*\]", "", t))) for t in (zh, own_loc(LANGS[1])[key])]
            self.assertEqual(*found, key)

    def test_every_key_and_call_exists(self):
        for lang in LANGS:
            keys = loc(lang)
            for name in own_texts():
                for _t, key in all_texts()[name]:
                    self.assertTrue(key == "" or key in keys, (lang, name, key))
            for key, text in own_loc(lang).items():
                for call in re.findall(r"\[(?:This|Root)\.(\w+)\]", text):
                    self.assertIn(call, all_texts(), (lang, key))
            files = "".join((MOD / rel).read_text(encoding="utf-8") for rel in (GUI, SGUI, DECISIONS))
            for key in set(re.findall(r'(?:text|buttonText|pdx_tooltip|tooltip|custom_effect_tooltip|custom_cost_text)\s*=\s*"?(DHGE_\w+)', files)):
                self.assertIn(key, keys, lang)
            for name in decisions():
                self.assertTrue({name, name + "_desc"} <= keys.keys(), name)
            for key in ("DHGE_s38_table_cat", "DHGE_s38_table_cat_desc", "DHGE_s38_party_unrest"):
                self.assertIn(key, keys)
            for cost in {child(d, "custom_cost_text") for d in decisions().values()} - {None}:
                self.assertTrue({cost, cost + "_blocked", cost + "_tooltip"} <= keys.keys(), cost)

    def test_every_own_key_is_used(self):
        code = "".join((MOD / rel).read_text(encoding="utf-8") for rel in OWN) + "".join(own_loc(LANGS[0]).values())
        code += (MOD / board.TEXTS).read_text(encoding="utf-8")
        words = set(re.findall(r"DHGE_\w+", code))
        for key in own_loc(LANGS[0]):
            self.assertTrue(key in words or re.sub(r"_(desc|blocked|tooltip)$", "", key) in words, key)

    def test_no_tooltip_refers_to_another_key(self):
        """A $KEY$ in a pdx_tooltip is printed as it stands."""
        for lang in LANGS:
            self.assertEqual([k for k, t in own_loc(lang).items() if "$" in t], [])

    def test_names_are_defined_once(self):
        for folder in ("scripted_triggers", "scripted_effects"):
            mine = [n.key for rel in OWN if folder in rel for n in parsed(rel)]
            self.assertEqual([k for k in mine if len(named(folder)[k]) != 1], [])
        texts = [child(n, "name") for f in (MOD / "common/scripted_localisation").glob("DHGE_s38_*.txt") for n in parse_file(f)]
        self.assertEqual([n for n in own_texts() if texts.count(n) != 1], [])
        for lang in LANGS:
            others = [read_loc(f).keys() for f in (MOD / f"localisation/{lang}").glob("*.yml") if f.name != LOC.format(lang).split("/")[-1]]
            self.assertEqual([k for k in own_loc(lang) if any(k in o for o in others)], [])

    def test_red_lines_name_both_causes(self):
        for lang, marks in (("simp_chinese", "、|，"), ("english", ", ")):
            for seat in (2, 3):
                self.assertRegex(own_loc(lang)[f"{P}t_seat{seat}_red"], marks)

    def test_reichenau_never_takes_the_office_himself(self):
        for lang, words in (("simp_chinese", "赖歇瑙(会)?来?接管"), ("english", "Reichenau (takes over|comes to take over|below 50)")):
            for key, text in own_loc(lang).items():
                self.assertNotRegex(text, words, key)

    def test_words_that_do_not_belong_here(self):
        for text in own_loc("simp_chinese").values():
            self.assertNotRegex(text, "不是.{0,20}而是|不仅|维茨勒本|——|\\\\n\\\\n\\\\n")
            self.assertNotRegex(text, r"\d 月|月 \d")
        self.assertEqual([k for k, t in own_loc("english").items() if re.search("[一-鿿]|Goering", t)], [])

    def test_option_like_names_are_short(self):
        for name in decisions():
            self.assertLessEqual(len(own_loc("simp_chinese")[name]), 22)


class TestStatus(unittest.TestCase):
    def test_every_note_has_its_own_sentence(self):
        notes = [4, 5, 6, 7, 8, 9, 10, 11, 14, 15, 20, 21, 22, 23, 24, 25, 31, 32, 33, 34, 35, 40, 41, 42, 43]
        keys = [table(t_note=n).text(P + "t_last") for n in notes]
        self.assertEqual(len(set(keys)), len(notes))
        self.assertNotIn(P + "t_last_none", keys)

    def test_a_newer_note_takes_the_place_of_an_older_result(self):
        ger = table(mut_note=1, mut_note_cmd=5)
        self.assertEqual(ger.text(P + "t_last"), P + "t_last_replaced")
        ger.take("foreign_press")
        self.assertEqual(ger.text(P + "t_last"), P + "t_last_press")

    def test_goring_on_monday(self):
        for numbers, flags, key in ((dict(gor_stage=1, obey=44), (), "up_1"), (dict(gor_stage=3, obey=40), (), "up_3"), (dict(gor_stage=2, obey=60), (), "down_2"),
                                    (dict(gor_stage=2, obey=60, credit=29), (), "both"), (dict(gor_stage=1, obey=44), ("gor_frozen",), "waits"),
                                    (dict(gor_stage=2, obey=50), (), "stays"), (dict(gor_stage=0), (), "done"), (dict(gor_stage=4), (), "moves")):
            self.assertEqual(table(flags, **numbers).text(P + "t_gor_next"), f"{P}t_gor_{key}")

    def test_the_ss_on_monday(self):
        self.assertEqual(table(("outcome_alive",), ss_stage=1).text(P + "t_ss_next"), P + "t_ss_up_1_alive")
        self.assertEqual(table(("barracks_isolated",), ss_stage=1).text(P + "t_ss_next"), P + "t_ss_shut")
        self.assertEqual(table(ss_stage=3).text(P + "t_ss_next"), P + "t_ss_up_3")

    def test_what_is_missing_agrees_with_the_judgement(self):
        dice = random.Random(90)
        for _ in range(400):
            flags = [f for f in ("route_military", "route_republic") if dice.random() < .5]
            ger = table(flags, page=2, day=80, obey=dice.choice((39, 40, 60)), credit=dice.choice((59, 60)), seat_gs=dice.choice((49, 50)), seat_civ=dice.choice((54, 55)),
                        oath=dice.randrange(4), offer=dice.choice((1, 1, 3)), need_obey_mil=60, need_gs=50, need_credit=60, need_civ=55, need_obey_rep=40)
            ger.focuses = {f for f in ("DHGE_GER_s38_election_law", "DHGE_GER_s38_martial_again") if dice.random() < .6}
            for n, way, pieces in ((1, "military", ("focus", "obey", "gs", "oath")), (2, "republic", ("focus", "credit", "civ", "obey", "oath"))):
                ready = ger.met(parse(f"DHGE_s38_can_{way}_trigger = yes"))
                key = ger.text(f"{P}t_end{n}")
                self.assertEqual(key.endswith("_ready"), ready)
                if key.endswith("_lacks"):
                    short = "mil" if n == 1 else "rep"
                    self.assertTrue(any(ger.text(f"{P}t_{short}_{p}") for p in pieces), (key, ger.vars, ger.flags, ger.focuses))

    def test_every_line_of_every_text_can_be_reached_by_its_own_words(self):
        """No entry hides behind an earlier one without a trigger."""
        for name in own_texts():
            self.assertTrue(all(trigger for trigger, _k in all_texts()[name][:-1]), name)
            self.assertFalse(all_texts()[name][-1][0], name)


class TestFiles(unittest.TestCase):
    def test_words_the_project_does_not_use(self):
        for rel in OWN:
            text = re.sub(r"#.*", "", (MOD / rel).read_text(encoding="utf-8"))
            self.assertEqual(text.count("{"), text.count("}"), rel)
            self.assertNotRegex(text, r"meta_effect|mean_time_to_happen|on_daily|[<>]=|recruit_character|random_list", rel)
            for word in re.findall(r"set_(?:temp_)?variable = \{ (\w+)|(?:set|clr)_country_flag = (\w+)", text):
                self.assertTrue(("".join(word)).startswith("DHGE_"), word)


if __name__ == "__main__":
    unittest.main()
