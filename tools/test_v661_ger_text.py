"""The military tree of 1933 after the September plot: no crown in the texts, the old words and numbers in every other game.

Also the page of 14 October that remembers who spoke on the radio (.28).
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tools.pdx_parser import Node, first_scalar, get_nodes, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parent.parent / "mod"
LANGS = ("simp_chinese", "english")
P = "DHGE_s38_"
COUP = P + "coup_done"
CROWN = {"simp_chinese": r"皇|帝国|王冠|加冕|霍亨索伦|温莎", "english": r"(?i)imperial|crown|coronation|hohenzollern|windsor|royal|kaiser|dynast"}
FOCUSES = {"DHGE_mil_anglo_german_entente": "entente", "DHGE_mil_v290_n03": "n03", "DHGE_mil_v290_n22": "n22"}
# Event -> prefix of its texts after the plot
EVENTS = {"DHGE_v290_ger_alt.48": "48", "DHGE_v290_ger_alt.67": "67", "DHGE_v290_ger_alt.89": "89",
          "DHGE_v290_ger_alt.90": "90", "DHGE_mil.29": "e29", "DHGE_mil.33": "e33"}
PANEL = ("DHGE_mil_balance_cat", "DHGE_mil_balance_cat_desc", "DHGE_mil_bal_favor_okh_desc", "DHGE_mil_bal_favor_crown",
         "DHGE_mil_bal_favor_crown_desc", "DHGE_mil_bal_resolve_crisis", "DHGE_mil_bal_resolve_crisis_desc")
COPIES = {"london_understanding": "DHGE_mil_anglo_german_understanding", "civil_quarrel": "DHGE_mil_crown_unrest",
          "guarantee_treaties": "DHGE_v290_MIL_mitteleuropa_crown"}


def loc(lang: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in ("DHGE_mil", "DHGE_s38_mil", "DHGE_v290_maj"):
        raw = (MOD / f"localisation/{lang}/{name}_l_{lang}.yml").read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), name
        out |= re.findall(r'^ ([\w.]+):0 "(.*)"$', raw.decode("utf-8-sig").replace("\r\n", "\n"), re.M)
    return out


LOC = {lang: loc(lang) for lang in LANGS}
OWN = {lang: {k: v for k, v in LOC[lang].items() if k.startswith(P)} for lang in LANGS}


def named(rel: str, key: str, attribute: str) -> dict[str, list[Node]]:
    return {strip_quotes(first_scalar(n.value, attribute) or ""): n.value for n in walk_nodes(parse_file(MOD / rel))
            if n.key == key and isinstance(n.value, list)}


TEXT = named("common/scripted_localisation/DHGE_s38_mil.txt", "defined_text", "name")


def holds(nodes: list[Node], facts: set[str]) -> bool:
    """Only flags, the state after the plot, and what the facts say. Anything else is an error."""
    def one(n: Node) -> bool:
        if n.key in ("NOT", "OR", "AND"):
            results = [one(c) for c in n.value]
            return {"NOT": not any(results), "OR": any(results), "AND": all(results)}[n.key]
        if n.key == COUP:
            return (COUP in facts) == (n.value == "yes")
        if n.key in ("has_country_flag", "has_idea"):
            return n.value in facts
        if n.key == "country_exists":
            return True
        if n.key == "has_war_with":
            return False
        raise AssertionError(f"line {n.line}: trigger {n.key}")
    return all(one(n) for n in nodes)


def pick(texts: list[Node], facts: set[str], key: str) -> str:
    return next(first_scalar(t.value, key) for t in texts
                if holds([c for g in get_nodes(t.value, "trigger") for c in g.value], facts))


def shown(key: str, lang: str, after: bool) -> str:
    facts = {COUP} if after else set()
    return re.sub(r"\[Root\.(\w+)\]", lambda m: LOC[lang][pick(get_nodes(TEXT[m[1]], "text"), facts, "localization_key")],
                  LOC[lang][key])


def effects(nodes: list[Node], facts: set[str]) -> list[Node]:
    out, taken = [], False
    for n in nodes:
        if n.key in ("if", "else_if", "else"):
            taken = taken and n.key != "if"
            if not taken and all(holds(c.value, facts) for c in get_nodes(n.value, "limit")):
                taken = True
                out += effects([c for c in n.value if c.key != "limit"], facts)
        elif re.fullmatch("[A-Z]{3}", n.key or "") and isinstance(n.value, list):
            out += effects(n.value, facts)
        else:
            out.append(n)
    return out


def event(name: str) -> list[Node]:
    file = "DHGE_mil_events.txt" if name.startswith("DHGE_mil.") else "DHGE_v290_ger_alt_events.txt"
    return named("events/" + file, "country_event", "id")[name]


def page(name: str, field: str, after: bool) -> str:
    """The key of the title or the description; exactly one may be true."""
    facts = {COUP} if after else set()
    keys = [first_scalar(n.value, "text") for n in event(name) if n.key == field
            and holds(get_nodes(n.value, "trigger")[0].value, facts)]
    assert len(keys) == 1, (name, field, keys)
    return keys[0]


class TestAfterThePlot(unittest.TestCase):
    def lines(self, after: bool, lang: str) -> dict[str, str]:
        focuses = named("common/national_focus/DHGE_mil_focus.txt", "focus", "id")
        out = {}
        for focus in FOCUSES:
            text = first_scalar(focuses[focus], "text")
            out |= {focus + part: shown(text + part, lang, after) for part in ("", "_desc")}
        for name in EVENTS:
            out |= {f"{name}.{field}": LOC[lang][page(name, field, after)] for field in ("title", "desc")}
            for option in get_nodes(event(name), "option"):
                key = first_scalar(option.value, "name")
                out[f"{name}.{key[-5:-4] if key.endswith('_opt') else key[-1]}"] = shown(key, lang, after)
        return out | {key: shown(key, lang, after) for key in PANEL}

    def test_no_crown_is_left(self):
        for lang in LANGS:
            for key, text in (self.lines(True, lang) | OWN[lang]).items():
                if not re.fullmatch(P + r"mil_67_\w_opt", key):
                    self.assertNotRegex(re.sub(r"\[\?.*?\]", "", text), CROWN[lang], (lang, key))
                    self.assertNotIn("[Root", text, key)

    def test_the_other_games_read_the_old_words(self):
        for lang in LANGS:
            lines = self.lines(False, lang)
            for focus in FOCUSES:
                for part in ("", "_desc"):
                    self.assertEqual(lines[focus + part], LOC[lang][focus + part])
            for name in EVENTS:
                for field, letter in (("title", "t"), ("desc", "d")):
                    self.assertEqual(lines[f"{name}.{field}"], LOC[lang][f"{name}.{letter}"])
            for letter in "ab":
                self.assertEqual(lines[f"DHGE_v290_ger_alt.67.{letter}"], LOC[lang][f"DHGE_v290_ger_alt.67.{letter}"])
            for key in PANEL:
                self.assertEqual(lines[key], LOC[lang][key + "_old"])
        self.assertEqual(self.lines(False, "english")["DHGE_mil_balance_cat"], "Imperial Tripartite Balance")
        self.assertIn("House of Hohenzollern: §Y[?DHGE_mil_bal_crown|0]§! / 100",
                      self.lines(False, "english")["DHGE_mil_balance_cat_desc"])

    def test_the_panel_names_every_number(self):
        for lang in LANGS:
            for after in (True, False):
                self.assertEqual(re.findall(r"\[\?(\w+)\|0\]", shown("DHGE_mil_balance_cat_desc", lang, after)),
                                 ["DHGE_mil_bal_okh", "DHGE_mil_bal_crown", "DHGE_mil_bal_junker"], (lang, after))

    def test_the_decisions_say_what_they_do(self):
        decisions = next(n.value for n in parse_file(MOD / "common/decisions/DHGE_mil_decisions.txt") if n.key == "DHGE_mil_balance_cat")
        for n in decisions:
            key = "DHGE_mil_" + n.key.removeprefix("DHGE_mil_") + "_desc"
            if key not in PANEL:
                continue
            numbers = {n.value[0].value.lstrip("-") for n in walk_nodes(get_nodes(n.value, "remove_effect")[0].value)
                       if n.key == "add_to_variable"}
            numbers |= {first_scalar(n.value, "days_remove")}
            for lang in LANGS:
                self.assertLessEqual(numbers, set(re.findall(r"\d+", shown(key, lang, True))), (key, lang))

    def test_rewards(self):
        focuses = named("common/national_focus/DHGE_mil_focus.txt", "focus", "id")

        def reward(focus, after):
            return effects(get_nodes(focuses[focus], "completion_reward")[0].value, {COUP} if after else set())

        for focus, new, old in (("DHGE_mil_anglo_german_entente", "london_understanding", None),
                                ("DHGE_mil_v290_n18", "guarantee_treaties", None)):
            ideas = [[n.value for n in reward(focus, after) if n.key == "add_ideas"] for after in (True, False)]
            self.assertEqual(ideas, [[P + new], [COPIES[new]]])
        for focus, new in (("DHGE_mil_anglo_german_entente", "staff_talks"), ("DHGE_mil_royal_marriages_europe", "officer_visits")):
            for after, wanted in ((True, P + new), (False, "DHGE_mil_royal_entente")):
                found = [first_scalar(n.value, "modifier") for n in reward(focus, after) if n.key == "add_opinion_modifier"]
                self.assertEqual(found, [wanted, wanted])

    def test_the_copies_have_the_old_numbers(self):
        def numbers(rel):
            return {n.key: {c.key: float(c.value) for c in get_nodes(n.value, "modifier")[0].value}
                    for n in walk_nodes(parse_file(MOD / rel)) if isinstance(n.value, list) and get_nodes(n.value, "modifier")}

        new = numbers("common/ideas/DHGE_s38_mil_ideas.txt")
        old = numbers("common/ideas/DHGE_mil_ideas.txt") | numbers("common/ideas/DHGE_v290_maj_ideas.txt")
        self.assertEqual(new, {P + a: old[b] for a, b in COPIES.items()})
        value = {n.key: first_scalar(n.value, "value") for name in ("DHGE_s38_mil_opinions", "DHGE_mil_opinion_modifiers")
                 for top in parse_file(MOD / f"common/opinion_modifiers/{name}.txt") for n in top.value}
        self.assertEqual({value[P + "staff_talks"], value[P + "officer_visits"]}, {value["DHGE_mil_royal_entente"]})

    def test_the_quarrel_begins_once_and_can_be_ended(self):
        option = get_nodes(event("DHGE_mil.33"), "option")[0].value
        category = next(n.value for n in parse_file(MOD / "common/decisions/DHGE_mil_decisions.txt") if n.key == "DHGE_mil_balance_cat")
        decision = next(n.value for n in category if n.key == "DHGE_mil_bal_resolve_crisis")
        for facts, idea in ((set(), "DHGE_mil_crown_unrest"), ({COUP}, P + "civil_quarrel")):
            self.assertEqual([n.value for n in effects(option, facts) if n.key == "add_ideas"], [idea])
            self.assertFalse(holds(get_nodes(decision, "visible")[0].value, facts))
            self.assertTrue(holds(get_nodes(decision, "visible")[0].value, facts | {idea}))
            ended = effects(get_nodes(decision, "remove_effect")[0].value, facts | {idea})
            self.assertEqual([n.value for n in ended if n.key == "remove_ideas"], [idea])
        weekly = walk_nodes(parse_file(MOD / "common/on_actions/DHGE_sd_on_actions.txt"))
        limit = next(n.value for n in weekly if n.key == "limit" and "DHGE_mil_unrest_fired" in str(n.value))
        self.assertLessEqual({"DHGE_mil_crown_unrest", P + "civil_quarrel"},
                             {c.value for n in limit if n.key == "NOT" for c in n.value})


class TestFiles(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(set(LOC["simp_chinese"]), set(LOC["english"]))
        used = {first_scalar(t.value, "localization_key") for body in TEXT.values() for t in get_nodes(body, "text")}
        used |= {page(name, field, True) for name in EVENTS for field in ("title", "desc")}
        used |= {f"{P}mil_67_{o}_opt" for o in "ab"} | {P + "staff_talks", P + "officer_visits"}
        used |= {P + idea + part for idea in COPIES for part in ("", "_desc")}
        self.assertEqual({k for k in used if k.startswith(P)}, set(OWN["english"]))
        self.assertLessEqual(used, set(LOC["english"]))
        called = {name for lang in LANGS for text in LOC[lang].values() for name in re.findall(r"\[Root\.(\w+)\]", text)}
        self.assertEqual(called, set(TEXT))

    def test_words(self):
        for key, text in OWN["simp_chinese"].items():
            self.assertNotRegex(text, r"不是[^。]*而是|不仅|\d{2,}月|\u3007|！|——", key)
        for key, text in OWN["english"].items():
            self.assertNotRegex(text, r"[\u4e00-\u9fff]|TODO|placeholder", key)

    def test_no_byte_order_mark_in_scripts(self):
        for rel in ("ideas/DHGE_s38_mil_ideas.txt", "opinion_modifiers/DHGE_s38_mil_opinions.txt", "scripted_localisation/DHGE_s38_mil.txt"):
            self.assertFalse((MOD / "common" / rel).read_bytes().startswith(b"\xef\xbb\xbf"), rel)


class TestNames(unittest.TestCase):
    def test_leeb_and_list_have_the_names_of_the_general_list(self):
        """The first night is written from its own data; test_v650_start1938_night.py asks there."""
        for name in ("border", "week"):
            text = (MOD / f"localisation/simp_chinese/DHGE_s38_{name}_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
            self.assertNotRegex(text, "莱布|李斯特", name)


class TestBeckOnTheRadio(unittest.TestCase):
    def test_the_country_heard_him_only_when_he_spoke_over_the_big_transmitter(self):
        text = get_nodes(named("common/scripted_localisation/DHGE_s38_autumn.txt", "defined_text", "name")[P + "au28_known"], "text")
        for flags, heard in (({"beck_yes"}, False), ({"beck_yes", "radio_yes"}, False), ({"beck_yes", "speech_beck"}, False),
                             ({"beck_yes", "radio_yes", "speech_witz"}, False), ({"beck_yes", "radio_yes", "speech_beck"}, True)):
            key = pick(text, {P + f for f in flags}, "localization_key")
            self.assertEqual(key, P + ("au28_known_radio" if heard else "au28_known_not"), flags)


if __name__ == "__main__":
    unittest.main()
