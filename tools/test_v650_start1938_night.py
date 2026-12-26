"""The first night of the 1938 start plays like the approved text.

Story runs tools/data/s38_first_night.json by its own rules (ported from the engine of the reading page). World compiles
the shipped script: events, queue, clock, dice, defaults and scripted localisation, and refuses every command it does
not know. Both play the same random games with the same dice and are compared window by window: paragraphs, options,
tooltips, result line, chances and the whole state. World also runs the clock events and the state effects of the
other files, so a tick that no longer fits the queue shows up here. Only what lies behind the coup is recorded.
The other answer of the first window, the history line, ends the night: World knows its effect by what it promises.
"""

from __future__ import annotations

import heapq
import json
import random
import re
import unittest
from functools import cache
from pathlib import Path

from tools import build_start1938_night as night_builder
from tools.pdx_parser import Node, first_scalar, get_nodes, parse_file, parse_text, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
STORY = Path(__file__).resolve().parent / "data/s38_first_night.json"
V = "DHGE_s38_"
EVENTS = ("DHGE_s38_ger_night.txt", "DHGE_s38_ger_clock.txt")
EFFECTS = ("DHGE_s38_night_effects.txt", "DHGE_s38_state_effects.txt", "DHGE_s38_cg_effects.txt",
           "_Narratives_scripted_effects.txt")
FROM_BORDER = ("DHGE_s38_raise_due_effect",)
# Owned by others and without influence on the first night; World only counts the calls.
RECORDED = {V + x for x in (
    "border_effect", "start_m1_effect", "end_m1_effect", "start_m2_effect", "regiment_check_effect",
    "debt_return_effect", "super_event_effect", "table_advance_effect")}
WEEK = {f"{V}ger.{n}" for n in (21, 22, 23, 24, 25, 26, 27, 57, 71, 72)}
# The clock up to 30 September 9:00. Later ticks belong to the week and are not run here.
TICKS = {f"{V}ger.{n}" for n in (900, 901, 902, 903, 904, 905, 906, 907, 908, 909, 917, 919, 920)}
END = 50
GAMES = 20_000

WINDOW = {".1": 1, ".2": 2, ".3": 3, ".4": 4, ".5": 5, ".5b": 6, ".6": 7, ".7": 8, ".8": 9, ".9": 10, ".11": 11,
          ".12": 11, ".13": 11, ".14": 11, ".11b": 12, ".15": 13, ".16": 14, ".16r": 15, ".18": 16, ".17": 17,
          ".19": 18, ".20": 19}
RECEIPT = {"": 0, "blank": 0, "wait": 1, "obey": 2, "refuse": 3}
CLAMPED = ("leak", "border", "obey", "credit", "seat_gs", "seat_wk3", "seat_ost", "seat_civ")
# Contract section 3: what the clock writes for a window nobody answered. None = no answer at all.
DEFAULTS = {".1": "a", ".2": "b", ".3": "c", ".4": "a", ".5": "a", ".5b": None, ".6": "a", ".7": "ba", ".8": "b",
            ".9": "e", ".11": "a", ".12": "c", ".13": "b", ".11b": "a", ".15": "c", ".16": None, ".16r": "a",
            ".18": "a", ".17": "a"}
LINE, NOON, DAWN = 3, 28, 45
# These windows follow each other while the clock stands still; their first line is the hour of the approved scene.
PAUSED = [".1", ".2", ".3", ".4", ".5", ".5b", ".6", ".7", ".8"]
# When a window opens for a player who answers at once, in hours from 28 September 8:00
HOURS = dict.fromkeys(range(1, 10), 0) | {
    10: 18, 11: 20, 12: 20, 13: 22, 14: 24, 15: 33, 16: 35, 17: 40, 18: 46, 19: 49}


# ---- the approved text

JS = re.compile(r"\s*(?:(\d+)|'([^']*)'|(Math\.max|Math\.min|\w+)|(&&|\|\||[=!]=|[<>!?:()+*/,-]))")


def js(source: str):
    """Compiles one JavaScript condition or sum of the approved text by rewriting it as a Python expression."""
    tokens, at = [], 0
    while at < len(source):
        found = JS.match(source, at)
        if not found:
            raise ValueError(f"unknown JavaScript: {source[at:]}")
        at = found.end()
        number, text, word, mark = found.groups()
        tokens.append(number or (repr(text) if text is not None else None) or mark or
                      {"Math.max": "max", "Math.min": "min"}.get(word) or f"s[{word!r}]")
    here = 0

    def ternary() -> str:
        nonlocal here
        out: list[str] = []
        while here < len(tokens) and tokens[here] not in (")", ":", ","):
            token = tokens[here]
            here += 1
            if token == "?":
                yes = ternary()
                here += 1
                return f"(({yes}) if ({' '.join(out)}) else ({ternary()}))"
            if token == "(":
                out.append("(" + ternary())
                while tokens[here] == ",":
                    here += 1
                    out.append("," + ternary())
                here += 1
                out.append(")")
            else:
                out.append({"&&": "and", "||": "or", "!": "not"}.get(token, token))
        return " ".join(out)

    python = ternary()
    if here != len(tokens):
        raise ValueError(f"trailing JavaScript: {source}")
    return eval(f"lambda s: {python}", {"__builtins__": {}, "max": max, "min": min})  # noqa: S307 - our own data


class Data:
    def __init__(self) -> None:
        raw = json.loads(STORY.read_text(encoding="utf-8"))
        self.start = raw["vars"]
        self.events = raw["events"]
        self.index = {e["id"]: i for i, e in enumerate(self.events)}
        self.dice: dict[str, list] = {}
        for die in raw["random"]:
            self.dice.setdefault(die["at"], []).append(
                (die["var"], [(value, js(weight)) for value, weight in die["weights"].items()]))
        for event in self.events:
            event["test"] = js(event["when"] or "1==1")
            for part in event["body"]:
                part["test"] = js(part.get("if") or "1==1")
            for option in event["options"]:
                option["test"] = js(option["when"] or "1==1")
                option["set"] = [(name, js(value.lstrip("+")) if value[:1] in ("+", "-") else None, value)
                                 for name, value in option["flags"].items()]


DATA = Data()


class Story:
    """One game by the rules of the approved text."""

    def __init__(self, luck: dict[str, float], rule: str = "") -> None:
        self.luck, self.state, self.rolled = luck, dict(DATA.start), {}
        self.state["rule"] = rule
        self.at, self.result = 0, ""
        self.enter()

    @property
    def event(self) -> dict | None:
        return DATA.events[self.at] if self.at is not None else None

    def enter(self) -> None:
        while self.at is not None:
            if self.at == len(DATA.events):
                self.at = None
                return
            self.roll(self.event["id"])
            if self.event["test"](self.state):
                return
            self.at += 1

    def roll(self, event_id: str) -> None:
        for name, weights in DATA.dice.get(event_id, ()):
            if name in self.rolled:
                continue
            table = [(value, max(0, weight(self.state))) for value, weight in weights]
            total = sum(w for _, w in table)
            self.rolled[name] = [w / total for _, w in table if w]
            left = self.luck.get(name, 0) * total
            for value, weight in table:
                if weight:
                    self.state[name] = value
                    left -= weight
                    if left < 0:
                        break

    def paragraphs(self) -> list[str]:
        return [part["text"] for part in self.event["body"] if part["test"](self.state)]

    def options(self) -> list[dict]:
        return [o for o in self.event["options"] if o["test"](self.state)]

    def choose(self, option: dict | None) -> None:
        before = dict(self.state)
        for name, value, text in option["set"] if option else ():
            self.state[name] = before[name] + value(before) if value else text
        for name in CLAMPED:
            self.state[name] = min(100, max(0, self.state[name]))
        self.result = option["result"] if option and "result" in option else self.result
        step = (option or {}).get("next") or self.event.get("next")
        self.at = self.at + 1 if not step else None if step == "end" else DATA.index[step]
        self.enter()

    def default(self) -> None:
        event = self.event["id"]
        if event == ".16":
            self.rolled |= dict.fromkeys(name for name, _ in DATA.dice[".16r"])
        keys = DEFAULTS[event]
        options = {o["key"]: o for o in self.options()}
        self.choose(next((options[k] for k in keys if k in options)) if keys else None)


# ---- the shipped script

# More than any order of the night costs, so that both games count the same sum.
POWER = 50


def localisation(language: str) -> dict[str, str]:
    path = MOD / "localisation" / language / f"DHGE_s38_night_l_{language}.yml"
    text = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    return {m[1]: m[2].replace("\\n", "\n") for m in re.finditer(r'^ ([\w.]+):0 "(.*)"$', text, re.M)}


def named(nodes: list[Node], attribute: str) -> dict[str, list]:
    return {first_scalar(n.value, attribute): n.value for n in nodes if isinstance(n.value, list)}


class Script:
    """The compiled script: every trigger and effect is a function of a World."""

    def __init__(self) -> None:
        self.effects: dict[str, object] = {}
        folder = MOD / "common/scripted_effects"
        self.source = {n.key: n.value for name in EFFECTS for n in parse_file(folder / name)}
        border = {n.key: n.value for n in parse_file(folder / "DHGE_s38_border_effects.txt")}
        self.source |= {name: border[name] for name in FROM_BORDER}
        for name in RECORDED | {V + "coup_settle_effect", V + "debt_effect"}:
            self.source.pop(name, None)
        parsed = {name: parse_file(MOD / "events" / name) for name in EVENTS}
        everything = [n for body in self.source.values() for n in walk_nodes(body)]
        everything += [n for nodes in parsed.values() for n in walk_nodes(nodes)]
        self.temporary = {n.value[0].key for n in everything if re.fullmatch(r"\w+_temp_variable", n.key or "")}
        self.events: dict[str, dict] = {}
        for name in EVENTS:
            for node in get_nodes(parsed[name], "country_event"):
                event = first_scalar(node.value, "id")
                if event in TICKS or name == EVENTS[0]:
                    self.events[event] = self.event(node.value)
        self.texts, self.text_keys = {}, set()
        for name, parts in named(parse_file(MOD / "common/scripted_localisation/DHGE_s38_night.txt"), "name").items():
            self.texts[name] = self.chooser([t.value for t in get_nodes(parts, "text")])
        self.loc = localisation("simp_chinese")
        self.pieces = {key: re.split(r"\[This\.(\w+)\]", text) for key, text in self.loc.items()}

    def chooser(self, variants: list[list[Node]]):
        """The key of the first variant whose trigger holds."""
        choice = "''"
        for body in reversed(variants):
            key, gate = strip_quotes(first_scalar(body, "localization_key")), get_nodes(body, "trigger")
            self.text_keys.add(key)
            choice = f"{key!r} if {self.every(gate[0].value)} else {choice}" if gate else repr(key)
        return eval(f"lambda w: {choice}", {})  # noqa: S307 - our own script

    def gate(self, body: list[Node]):
        found = get_nodes(body, "trigger")
        return self.trigger(found[0].value) if found else None

    def event(self, body: list[Node]) -> dict:
        now = get_nodes(body, "immediate")
        return {
            "hidden": first_scalar(body, "hidden") == "yes",
            "timeout": first_scalar(body, "timeout_days"),
            "trigger": self.gate(body),
            "immediate": self.effect(now[0].value) if now else None,
            "desc": first_scalar(body, "desc"),
            "title": first_scalar(body, "title"),
            "options": [{
                "name": first_scalar(o.value, "name"),
                "trigger": self.gate(o.value),
                "tooltip": first_scalar(o.value, "custom_effect_tooltip"),
                "effect": self.effect([n for n in o.value if n.key not in ("name", "trigger", "ai_chance")]),
                "weight": int(first_scalar(chance[0].value, "base")) if (chance := get_nodes(o.value, "ai_chance")) else 1,
            } for o in get_nodes(body, "option")],
        }

    # Triggers become one Python expression each: twenty thousand games ask them millions of times.

    def trigger(self, nodes: list[Node]):
        return eval(f"lambda w: {self.every(nodes)}", {})  # noqa: S307 - our own script

    def every(self, nodes: list[Node]) -> str:
        return "(" + " and ".join(self.condition(n) for n in nodes) + ")"

    def condition(self, node: Node) -> str:
        key, value = node.key, node.value
        if key == "AND":
            return self.every(value)
        if key == "OR":
            return "(" + " or ".join(self.condition(n) for n in value) + ")"
        if key == "NOT":
            if len(value) != 1:
                raise AssertionError(f"line {node.line}: NOT with several children is read differently by readers")
            return f"(not {self.condition(value[0])})"
        if key == "has_country_flag":
            return f"({value!r} in w.flags)"
        if key == "has_global_flag":
            return f"({value!r} in w.globals)"
        if key == V + "coup_done":
            return f"({V + 'coup_succeeded'!r} in w.globals)"
        if key == V + "history_line":
            return f"({V + 'call_arrived'!r} in w.globals)"
        if key == "has_game_rule" and first_scalar(value, "rule") == "DHGE_S38_CALL":
            return f"(w.rule == {first_scalar(value, 'option')!r})"
        if key == "is_ai":
            return f"(w.ai == {value == 'yes'})"
        if key == "has_idea":
            return f"({value!r} in w.ideas)"
        if key == "has_political_power":
            return f"(w.power {node.op} {int(value)})"
        if key == "check_variable":
            (test,) = value
            sign = {"=": "==", "<": "<", ">": ">"}[test.op]
            return f"({self.reading(test.key)} {sign} {self.reading(test.value)})"
        raise AssertionError(f"line {node.line}: unknown trigger {key}")

    def reading(self, text: str) -> str:
        if re.fullmatch(r"-?\d+", text):
            return text
        # A temporary variable hides the lasting one of the same name.
        return f"w.read({text!r})" if text in self.temporary else f"w.vars.get({text!r}, 0)"

    # Effects become one Python function each.

    def effect(self, nodes: list[Node]):
        space: dict = {"call": self.effects}
        exec("def run(w):\n" + "\n".join(self.block(nodes, 1)), space)  # noqa: S102 - our own script
        return space["run"]

    def block(self, nodes: list[Node], depth: int) -> list[str]:
        lines, chain = ["\t" * depth + "pass"], False
        for node in nodes:
            if node.key in ("if", "else_if", "else"):
                limit = get_nodes(node.value, "limit")
                if bool(limit) == (node.key == "else") or (node.key != "if" and not chain):
                    raise AssertionError(f"line {node.line}: {node.key} and its limit")
                word = {"if": "if ", "else_if": "elif ", "else": "else"}[node.key]
                lines.append("\t" * depth + word + (self.every(limit[0].value) if limit else "") + ":")
                lines += self.block([n for n in node.value if n.key != "limit"], depth + 1)
                chain = node.key != "else"
            elif node.key == "random_list":
                sides = [n for n in node.value if n.key != "seed"]
                weights = ", ".join(self.reading(n.key.removeprefix("temp_var:")) for n in sides)
                lines.append("\t" * depth + f"side = w.throw(({weights}))")
                for n, side in enumerate(sides):
                    lines.append("\t" * depth + f"{'elif' if n else 'if'} side == {n}:")
                    lines += self.block(side.value, depth + 1)
                chain = False
            elif node.key == "hidden_effect":
                lines += self.block(node.value, depth)
                chain = False
            elif node.key not in ("log", "custom_effect_tooltip", "scoped_play_song"):
                lines.append("\t" * depth + self.command(node))
                chain = False
        return lines

    def command(self, node: Node) -> str:
        key, value = node.key, node.value
        simple = {
            "set_country_flag": "w.flags.add", "clr_country_flag": "w.flags.discard",
            "set_global_flag": "w.globals.add", "add_ideas": "w.ideas.add", "remove_ideas": "w.ideas.remove",
        }
        if key in simple and isinstance(value, str):
            return f"{simple[key]}({value!r})"
        if key == "add_political_power":
            return f"w.power += {int(value)}"
        if key == "set_political_power":
            return f"w.power = {int(value)}"
        if key == "country_event":
            return f"w.book({first_scalar(value, 'id')!r}, {int(first_scalar(value, 'hours') or 0)})"
        if key in ("clamp_variable", "clamp_temp_variable"):
            name = first_scalar(value, "var")
            low, high = (self.reading(first_scalar(value, x)) for x in ("min", "max"))
            return f"{self.place(name, key)} = max({low}, min({high}, {self.reading(name)}))"
        found = re.fullmatch(r"(set|add_to|subtract_from|multiply)(_temp)?_variable", key or "")
        if found:
            (change,) = value
            old = {"set": "", "add_to": " + ", "subtract_from": " - ", "multiply": " * "}[found[1]]
            old = old and self.reading(change.key) + old
            return f"{self.place(change.key, key)} = {old}{self.reading(change.value)}"
        if value == "yes" and key in RECORDED:
            return f"w.calls.append({key!r})"
        if value == "yes" and key == V + "coup_settle_effect":
            return "w.settle()"
        if value == "yes" and key == V + "history_start_effect":
            self.scripted(V + "abort_effect")
            return "w.arrive()"
        if value == "yes" and key == V + "debt_effect":
            return f"w.vars['debt'] += {self.reading(V + 'debt_change')}"
        if value == "yes" and key in self.source:
            self.scripted(key)
            return f"call[{key!r}](w)"
        raise AssertionError(f"line {node.line}: unknown effect {key}")

    @staticmethod
    def place(name: str, command: str) -> str:
        return f"w.{'temps' if 'temp' in command else 'vars'}[{name!r}]"

    def scripted(self, name: str):
        if name not in self.effects:
            self.effects[name] = None
            inner = self.effect(self.source[name])
            die = re.fullmatch(V + r"roll_(\w+)_effect", name)

            def roll(w):
                outer, w.die = w.die, die[1]
                inner(w)
                w.die = outer
            self.effects[name] = roll if die else inner
        if self.effects[name] is None:
            raise AssertionError(f"{name} calls itself")
        return self.effects[name]


@cache
def script() -> Script:
    return Script()


class World:
    """Germany from 28 September 8:00. Hours are counted from there."""

    def __init__(self, luck: dict[str, float], rule: str = "DEFAULT") -> None:
        self.script, self.luck, self.die, self.rule, self.ai = script(), luck, None, rule, False
        self.flags: set[str] = set()
        self.globals: set[str] = set()
        self.ideas: set[str] = set()
        self.vars: dict[str, float] = {"debt": 72}
        self.power: float = POWER
        self.temps: dict[str, float] = {}
        self.rolled: dict[str, list[float]] = {}
        self.calls: list[str] = []
        self.settled = 0
        self.hour, self.early, self.serial = 0, 0, 0
        self.clock: list[tuple] = []
        self.screen: list[str] = []
        self.shown: set[str] = set()
        self.run(self.script.scripted(V + "init_effect"))

    def read(self, name: str) -> float:
        return self.temps[name] if name in self.temps else self.vars.get(name, 0)

    def throw(self, weights: tuple) -> int:
        """The side of the die that is being rolled; the die is known by the name of its effect."""
        total = sum(weights)
        if min(weights) <= 0:
            raise AssertionError(f"weights {weights} of the die {self.die}")
        self.rolled[self.die] = [x / total for x in weights]
        left, side = self.luck[self.die] * total, 0
        for side, weight in enumerate(weights):
            left -= weight
            if left < 0:
                break
        return side

    def settle(self) -> None:
        if V + "coup_succeeded" not in self.globals and V + "plot_aborted" not in self.globals:
            self.globals.add(V + "coup_succeeded")
            self.settled += 1

    def arrive(self) -> None:
        """DHGE_s38_history_effects.txt after a player's start: the line is chosen once, and the clock of the plot is stopped."""
        if not {V + "call_missed", V + "call_arrived"} & self.globals:
            self.globals.add(V + "call_arrived")
            self.script.effects[V + "abort_effect"](self)

    def book(self, name: str, hours: int) -> None:
        # A delay that starts inside "immediate" runs out one hour early.
        self.serial += 1
        heapq.heappush(self.clock, (self.hour + (hours - self.early if hours else 0), self.serial, name))

    def run(self, effect, immediate: bool = False) -> None:
        """One effect with everything it fires without a delay."""
        self.temps, self.early = {}, int(immediate)
        effect(self)
        while self.clock and self.clock[0][0] <= self.hour:
            self.fire(heapq.heappop(self.clock)[2])

    def fire(self, name: str) -> None:
        if name in WEEK:
            self.screen.append(name)
            return
        event = self.script.events[name]
        self.temps = {}
        if event["trigger"] and not event["trigger"](self):
            return
        if not event["hidden"]:
            self.screen.append(name)
            self.shown.add(name)
        if event["immediate"]:
            self.early = 1
            event["immediate"](self)

    def tick(self) -> None:
        """To the next hour with an event."""
        self.hour = self.clock[0][0]
        while self.clock and self.clock[0][0] <= self.hour:
            self.fire(heapq.heappop(self.clock)[2])

    def until(self, hour: int) -> None:
        while self.clock and self.clock[0][0] < hour:
            self.tick()

    @property
    def open(self) -> int:
        return self.vars.get(V + "open", 0)

    def allowed(self, name: str) -> list[dict]:
        self.temps = {}
        return [o for o in self.script.events[name]["options"] if not o["trigger"] or o["trigger"](self)]

    def live(self) -> list[str]:
        """Windows on screen that can still change something."""
        return [n for n in self.screen if n in WEEK or self.allowed(n)[0]["name"] != V + "ger.late"]

    def choose(self, name: str, option: dict) -> None:
        self.screen.remove(name)
        self.run(option["effect"])

    def text(self, key: str | None) -> str:
        """A line of localisation with the scripted parts filled in."""
        if not key:
            return ""
        pieces = list(self.script.pieces[key])
        for i in range(1, len(pieces), 2):
            pieces[i] = self.scripted_text(pieces[i])
        return "".join(pieces)

    def scripted_text(self, name: str) -> str:
        return self.text(self.script.texts[name](self))

    def snapshot(self) -> tuple:
        return dict(self.vars), set(self.flags), set(self.globals), sorted(self.clock), self.settled


EVENT_ID = {e["id"]: f"{V}ger.{ {'.5b': 105, '.11b': 111, '.16r': 116}.get(e['id'], e['id'][1:]) }"
            for e in DATA.events}


# Asked by one window only. The page rolls them in every game, the script when that window opens.
OWN_DICE = {"chase": ".13", "beck": ".15"}
TEXTS = [n for n, v in DATA.start.items() if isinstance(v, str) and not re.fullmatch(r"r\d|f\d|halt|rule", n)]
NUMBERS = {n: n if n == "debt" else V + n for n, v in DATA.start.items() if not isinstance(v, str) and n != "pp"}
RECEIPTS = {f"r{n}": f"{V}r{n}" for n in range(1, 10)}


def every_flag() -> set[str]:
    """All values a text variable can take, as flags."""
    values = {(n, text) for e in DATA.events for o in e["options"] for n, total, text in o["set"] if not total}
    values |= {(n, v) for dice in DATA.dice.values() for n, weights in dice for v, _ in weights}
    return {f"{V}{n}_{v}" for n, v in values if n in TEXTS}


ALL_FLAGS = every_flag()


class Game:
    """The same game in both; check() compares them at the open window."""

    def __init__(self, test: unittest.TestCase, seed: int, rule: str = "DEFAULT") -> None:
        self.test, self.seed, self.rng = test, seed, random.Random(seed)
        self.luck = {name: self.rng.random() for dice in DATA.dice.values() for name, _ in dice}
        self.world, self.story = World(self.luck, rule), Story(self.luck, "" if rule == "DEFAULT" else rule.lower())
        self.answered: list[str] = []

    def fail(self, what: str, got: object, wanted: object) -> None:
        event = self.story.event and self.story.event["id"]
        self.test.fail(f"game {self.seed}, hour {self.world.hour}, window {event}, after {self.answered}: {what}\n"
                       f"  game script: {got!r}\n  approved:    {wanted!r}")

    def same(self, what: str, got: object, wanted: object) -> None:
        if got != wanted:
            self.fail(what, got, wanted)

    def check_state(self) -> None:
        world, state = self.world, dict(self.story.state)
        for name, event in OWN_DICE.items():
            if EVENT_ID[event] not in world.shown:
                state[name] = ""
        self.same("numbers", {n: world.vars[key] for n, key in NUMBERS.items()}, {n: state[n] for n in NUMBERS})
        self.same("political power", world.power - POWER, state["pp"])
        self.same("receipts", [world.vars[key] for key in RECEIPTS.values()], [RECEIPT[state[n]] for n in RECEIPTS])
        self.same("answers", world.flags & ALL_FLAGS,
                  {f"{V}{n}_{state[n]}" for n in TEXTS if state[n] and state[n] != DATA.start[n]})
        # The receipt of a command is rolled only when it was called a second time; the board asks for that call.
        self.same("second calls", {n: world.vars.get(f"{V}again_{n}", 0) for n in "3456"},
                  {n: int(len(self.story.rolled.get("r" + n) or ()) > 1) for n in "3456"})
        for name, chances in world.rolled.items():
            wanted = self.story.rolled[name]
            if len(chances) != len(wanted) or any(abs(a - b) > 1e-9 for a, b in zip(chances, wanted)):
                self.fail(f"chances of {name}", chances, wanted)
        for name, chances in self.story.rolled.items():
            if chances and len(chances) > 1 and name not in world.rolled and state[name]:
                self.fail(f"chances of {name}", None, chances)

    def check(self, seen: set | None = None) -> str:
        """The open window; seen collects what was shown."""
        world, story = self.world, self.story
        event = story.event
        name = EVENT_ID[event["id"]]
        self.same("window", world.live(), [name])
        # The coup is settled by the last answer of four o'clock, not before and not by a later deadline.
        self.same("settled", world.settled, int(WINDOW[event["id"]] > 12))
        self.check_state()
        body = story.paragraphs()
        if seen is not None:
            seen.update((event["id"], "text", x) for x in body)
        if 2 <= WINDOW[event["id"]] <= 9:
            body = [story.result, *body]
        if event["id"] in PAUSED:
            body = [event["time"], *body]
        self.same("text", world.text(world.script.events[name]["desc"]).rstrip("\n"), "\n".join(body))
        self.same("title", world.text(world.script.events[name]["title"]), event["title"])
        shown = [(world.text(o["name"]), world.text(o["tooltip"])) for o in world.allowed(name)]
        self.same("options", shown, [(o["text"], o["effects"]) for o in story.options()])
        return name

    def answer(self, seen: set | None = None) -> None:
        name, options = EVENT_ID[self.story.event["id"]], self.story.options()
        # The history line ends the game, so only one game in ten takes it.
        n = int(self.seed % 10 == 9 and len(options) > 1) if self.story.event["id"] == ".1" else self.rng.randrange(len(options))
        if seen is not None:
            seen.add((self.story.event["id"], "option", options[n]["text"], options[n]["effects"]))
        self.answered.append(self.story.event["id"] + options[n]["key"])
        self.world.choose(name, self.world.allowed(name)[n])
        self.story.choose(options[n])
        result = self.world.scripted_text(V + "last_result")
        self.same("result", result, options[n]["result"])

    def past(self, limit: int) -> None:
        """The clock has answered everything up to this window."""
        while self.story.event and WINDOW.get(self.story.event["id"], 99) <= limit and \
                self.story.event["id"] != ".14":
            self.answered.append(self.story.event["id"] + " by the clock")
            self.story.default()


def play(test: unittest.TestCase, seed: int, seen: set) -> Game:
    """Every window answered the moment it opens."""
    game = Game(test, seed)
    world, story = game.world, game.story
    while story.event and story.event["id"] != ".90":
        while not world.open:
            world.tick()
        game.check(seen)
        game.same("hour", world.hour, HOURS[world.open])
        game.answer(seen)
    return game


def quiet(test: unittest.TestCase, world: World) -> None:
    """The history line: whatever the clock of the plot had booked, nothing of it happens."""
    before = {n: v for n, v in world.vars.items() if n.startswith(V)}
    world.until(END)
    test.assertEqual(world.globals, {V + "call_arrived", V + "plot_aborted"})
    test.assertEqual((world.settled, world.open, world.screen, world.calls), (0, 0, [], [V + "debt_return_effect"]))
    test.assertEqual({n: v for n, v in world.vars.items() if n.startswith(V)}, before)


class StoryRules(unittest.TestCase):
    """The rules above, before anything is compared with them."""

    def test_js(self) -> None:
        for source, wanted in {
            "a=='x'&&!(b=='y'||n>3)": True, "n==3?(b=='y'?1:2):0": 2, "Math.max(5,Math.min(95,n+100))": 95,
            "(100-Math.max(5,n))*2/3": 95 * 2 / 3, "a!='x'||n<3": False, "1==1?n*2:0": 6,
        }.items():
            self.assertEqual(js(source)({"a": "x", "b": "z", "n": 3}), wanted, source)
        for broken in ("a=='x'%2", "a)"):
            self.assertRaises(ValueError, js, broken)

    def test_one_path_by_hand(self) -> None:
        """The start, one known path, and its numbers added up by hand."""
        story = Story(dict.fromkeys((n for d in DATA.dice.values() for n, _ in d), 0.0))
        for wanted, key in ((".1", "a"), (".2", "a"), (".3", "b"), (".4", "a"), (".5", "a"), (".5b", "b"), (".6", "a"),
                            (".7", "b"), (".8", "a"), (".9", "e")):
            self.assertEqual(story.event["id"], wanted)
            story.choose(next(o for o in story.options() if o["key"] == key))
        state = story.state
        self.assertEqual((story.event["id"], state["leak"], state["border"], state["credit"]), (".11", 50, 80, 32))
        # 45 + 10 + 15 - 20 for the leak; 30 - 20; 25 - 10 + 5 + 20 for the leak + 10 for the guard in Berlin
        self.assertEqual([round(x * 110, 6) for x in story.rolled["outcome"]], [50, 10, 50])


class ApprovedText(unittest.TestCase):
    """What the lines of the approved text promise, held against its own numbers."""

    CALLS = {"勒布": "f5", "利斯特": "f6", "伦德施泰特": "f3", "赖歇瑙": "f4", "米尔希": "r8", "亚当": "r2",
             "屈希勒尔": "r7", "雷德尔": "r9"}

    def option(self, event: str, key: str) -> dict:
        return next(o for o in DATA.events[DATA.index[event]]["options"] if o["key"] == key)

    def test_without_the_exchange_the_first_three_calls_suffer(self) -> None:
        self.assertIn("头三个电话 -20%", self.option(".6", "c")["effects"])
        weights = dict(DATA.dice[".16r"])
        orders = {"front": ["f3", "f4", "f5", "f6"]}
        for key, plan in (("b", "wide"), ("c", "hard")):
            option = self.option(".16", key)
            self.assertEqual(option["flags"]["plan"], plan)
            line = option["effects"].split("各一次")[0]
            orders[plan] = sorted((c for n, c in self.CALLS.items() if n in line),
                                  key=lambda c: next(line.index(n) for n, x in self.CALLS.items() if x == c))
            self.assertEqual(len(orders[plan]), 6)
        for plan, calls in orders.items():
            chance = {phone: {c: dict(weights[c])["obey"](DATA.start | {"plan": plan, "phone": phone, "call": 0, "front": 0})
                              for c in calls} for phone in ("yes", "no")}
            lost = {c: chance["yes"][c] > chance["no"][c] for c in calls}
            # Plan a names no order; Reichenau, the hard one, is the fourth call there.
            hit = {"f3", "f5", "f6"} if plan == "front" else set(calls[:3])
            self.assertEqual(lost, {c: c in hit for c in calls}, plan)

    def test_the_player_is_told_that_the_clock_starts(self) -> None:
        english = localisation("english")
        for option in DATA.events[DATA.index[".8"]]["options"]:
            self.assertIn("先暂停再读。9月29日四点以前的事，到当天中午十二点", option["effects"])
            self.assertIn("其余的等到9月30日五点", option["effects"])
            for part in ("pause whenever a page opens", "before 4:00 on 29 September", "by noon that day, the rest at 5:00 on 30 September"):
                self.assertIn(part, english[f"{V}ger.8.{option['key']}_tt"])

    def test_the_two_deadlines_are_those_of_the_clock(self) -> None:
        """At noon every window up to .9 is closed and none after it; those of four o'clock last until 5:00 the next day."""
        luck = {name: 0.0 for dice in DATA.dice.values() for name, _ in dice}
        world = World(luck)
        for number, side in ((1, 0), (2, 0), (3, 1), (4, 0), (5, 0), (105, 1), (6, 0), (7, 0), (8, 0)):  # .105.b: one more column
            name = f"{V}ger.{number}"
            self.assertEqual(world.live(), [name])
            world.choose(name, world.allowed(name)[side])
        self.assertIn(V + "focus_column", world.flags)
        world.until(NOON)
        self.assertEqual(world.live(), [f"{V}ger.9"])
        world.tick()
        self.assertEqual((world.hour, V + "b3_none" in world.flags, world.open), (NOON, True, 11))
        world.until(DAWN)
        self.assertEqual(world.open, 11)
        world.tick()
        self.assertGreater(world.vars[V + "at"], 11)

    def test_the_commanders_have_the_names_of_the_general_list(self) -> None:
        people = (MOD / "localisation/simp_chinese/replace/_DH_Characters_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        said = STORY.read_text(encoding="utf-8")
        for person, name, other in (("GER_Wilhelm_List", "利斯特", "李斯特"), ("GER_Wilhelm_Ritter_von_Leeb", "勒布", "莱布")):
            self.assertIn(name, re.search(rf'^ {person}:\d* "(.*?)"', people, re.M)[1])
            self.assertIn(name, said)
            self.assertNotIn(other, said)

    def test_no_promise_without_a_rule(self) -> None:
        """The Leibstandarte comes back in no rule, and nobody asks who signed; the cheaper next decree is real."""
        self.assertEqual(self.option(".5b", "c")["effects"], "脱逃 -5。边境紧张 +5")
        self.assertNotIn("三天内", self.option(".20", "a")["effects"])
        lines = (MOD / "localisation/simp_chinese/DHGE_s38_autumn_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        less, more = (int(re.search(rf"ger\.35\.{k}_tt:0 \"政治点 -(\d+)", lines)[1]) for k in ("a", "a_ignored"))
        self.assertLess(less, more)


class SameGame(unittest.TestCase):
    def test_random_games(self) -> None:
        """Every window, text, option, number and chance of many games; and all of them were seen."""
        seen: set = set()
        ends: dict[str, int] = {}
        for seed in range(GAMES):
            game = play(self, seed, seen)
            world, state = game.world, game.story.state
            if game.answered == [".1b"]:
                quiet(self, world)
                ends["history"] = ends.get("history", 0) + 1
                continue
            aborted = state["outcome"] == "abort"
            world.until(END)
            if aborted:
                self.last_page(game, seen)
            else:
                self.assertEqual({f"{V}halt_{state['halt']}"}, {f for f in world.flags if f.startswith(V + "halt_")})
                game.check_state()
            self.assertEqual((world.settled, V + "plot_aborted" in world.globals), (int(not aborted), aborted))
            self.assertEqual(world.calls.count(V + "border_effect"), 1)
            self.assertEqual((world.open, [n for n in world.screen if n not in WEEK]), (0, []))
            end = "abort" if aborted else state["halt"]
            ends[end] = ends.get(end, 0) + 1
        # The line about the running clock needs the opening film: test_v670_start1938_cg.
        everything = {(e["id"], "text", part["text"]) for e in DATA.events for part in e["body"] if part["if"] != "cg=='late'"}
        everything |= {(e["id"], "option", o["text"], o.get("effects", "")) for e in DATA.events for o in e["options"]}
        self.assertEqual(everything - seen, set())
        self.assertEqual(set(ends), {"abort", "halt", "partial", "war", "history"})

    def last_page(self, game: Game, seen: set) -> None:
        world, story = game.world, game.story
        name = EVENT_ID[".90"]
        self.assertEqual(world.screen, [name], game.answered)
        self.assertEqual(world.text(world.script.events[name]["desc"]).rstrip("\n"), "\n".join(story.paragraphs()))
        (option,), (wanted,) = world.allowed(name), story.options()
        self.assertEqual((world.text(option["name"]), world.text(option["tooltip"])),
                         (wanted["text"], wanted["effects"]))
        seen.update((".90", "text", x) for x in story.paragraphs())
        seen.add((".90", "option", wanted["text"], wanted["effects"]))
        world.choose(name, option)


class Deadlines(unittest.TestCase):
    """The clock goes on although a window is open."""

    def drive(self, game: Game, wait) -> None:
        """wait(window) = hours before the player answers it, None = never. Ends after 30 September 9:00."""
        world, story = game.world, game.story
        due: dict[int, float] = {}
        while story.event and story.event["id"] != ".90":
            window = world.open
            if window:
                game.check()
                self.assertEqual(window, WINDOW[story.event["id"]], game.answered)
                due.setdefault(window, None if wait(window) is None else world.hour + wait(window))
            next_tick = world.clock[0][0] if world.clock else 99
            answer = due.get(window) if window else None
            if answer is not None and answer < next_tick:
                world.hour = max(world.hour, answer)
                game.answer()
                continue
            if next_tick >= END:
                return
            before = world.vars[V + "at"]
            world.tick()
            self.assertLessEqual(len(world.live()), 1)
            self.assertEqual(len(world.live()), int(world.open > 0), (game.seed, world.hour, world.screen))
            self.follow(game, before)
            self.stale(game)

    def follow(self, game: Game, before: int) -> None:
        """Lets the approved text take the answers that the clock was allowed to give at this hour."""
        world, story = game.world, game.story
        # At 11:00 the clock answers the first window only where the game rule has left one answer.
        if world.hour == LINE and before < 1 and world.rule == "MISSED":
            game.past(1)
        elif world.hour == NOON and before < 11 and story.event and WINDOW.get(story.event["id"], 0) < 11:
            game.past(10)
        elif world.hour == DAWN:
            if story.event["id"] == ".14":
                self.assertIn(V + "plot_aborted", world.globals)
                story.choose(story.options()[0])
            else:
                game.past(17)
        if story.event and story.event["id"] != ".90" and not world.open:
            self.assertGreaterEqual(WINDOW[story.event["id"]], world.vars[V + "due"], game.answered)

    def stale(self, game: Game) -> None:
        """Answers every old window, also with the options that were on it when it opened. Nothing may happen."""
        world = game.world
        live = world.live()
        for name in [n for n in world.screen if n not in live and n not in WEEK]:
            before = world.snapshot()
            (late,) = world.allowed(name)
            self.assertEqual(world.text(late["name"]), "已经来不及了")
            for option in world.script.events[name]["options"]:
                world.run(option["effect"])
            self.assertEqual(world.snapshot(), before, name)
            world.screen.remove(name)

    def finish(self, game: Game) -> None:
        world, state = game.world, game.story.state
        if game.answered == [".1b"]:
            quiet(self, world)
            return
        world.until(END)
        if state["outcome"] == "abort":
            self.assertEqual((world.settled, world.screen[-1:]), (0, [EVENT_ID[".90"]]), game.answered)
        else:
            self.assertEqual(world.settled, 1, game.answered)
            self.assertIn(f"{V}halt_{state['halt']}", world.flags)
        self.assertEqual(world.calls.count(V + "border_effect"), 1)
        self.assertGreaterEqual(world.hour, 46)

    def test_never_click(self) -> None:
        for seed in range(400):
            game = Game(self, seed, ("DEFAULT", "MISSED")[seed % 2])
            self.drive(game, lambda window: None)
            self.finish(game)
            self.assertIn(V + "call_missed", game.world.globals)
            if game.story.state["outcome"] != "abort":
                self.assertEqual(game.world.open, 18)
                self.assertEqual({game.world.vars[f"{V}r{n}"] for n in range(2, 10)}, {0})

    def test_stop_at_each_window(self) -> None:
        for last in range(1, 20):
            stopped = 0
            for seed in range(60):
                game = Game(self, seed)
                self.drive(game, lambda window: 0 if window < last else None)
                self.finish(game)
                stopped += any("by the clock" in x for x in game.answered)
            self.assertEqual(stopped > 0, last < 18, last)

    def test_slow_player(self) -> None:
        """Random hours before every answer, so the queue, the late night and the deadlines meet in every order."""
        for seed in range(1500):
            game = Game(self, seed, ("DEFAULT", "DEFAULT", "MISSED")[seed % 3])
            rng = random.Random(-seed - 1)
            hours = {n: rng.choice((0, 0, 0, 0, 1, 2, 5, 9, 14, 30, None)) for n in range(1, 20)}
            self.drive(game, hours.get)
            self.finish(game)

    def test_broadcast_follows_a_late_night(self) -> None:
        """.15 two hours and .16 four hours after four o'clock was settled, whoever opened that window."""
        for wait, start in ((0, 20), (22, 22), (None, 28)):
            opened = {}
            for seed in range(60):
                game = Game(self, seed)
                world = game.world
                while world.hour <= start + 4 and (world.clock or world.open):
                    window = world.open
                    if window:
                        opened.setdefault(window, set()).add(world.hour)
                        if wait is None and window < 11:
                            window = 0
                        elif window == 9 and world.hour < wait:
                            world.hour = wait
                    if window:
                        name = world.live()[0]
                        world.choose(name, world.allowed(name)[0])
                    else:
                        world.tick()
            self.assertEqual([opened[n] for n in (11, 13, 14)], [{start}, {start + 2}, {start + 4}], wait)


class TheAmbassador(unittest.TestCase):
    """The first window decides the line of the game, or the game rule did it before the start."""

    LUCK = dict.fromkeys((n for dice in DATA.dice.values() for n, _ in dice), 0.0)
    FIRST = V + "ger.1"

    def behind_the_film(self, rule: str = "DEFAULT") -> World:
        """The start as the player sees it: the opening is on screen and the queue waits for it."""
        world = World(self.LUCK)
        world.rule, world.serial, world.vars = rule, 0, {"debt": 72}
        for kept in (world.clock, world.screen, world.flags, world.globals, world.shown):
            kept.clear()
        for effect in ("cg_open_effect", "init_effect"):
            world.run(world.script.scripted(V + effect))
        self.assertEqual((world.screen, world.globals), ([], set()))
        return world

    def names(self, world: World) -> list[str]:
        return [o["name"] for o in world.allowed(self.FIRST)]

    def test_in_time_there_is_no_night(self) -> None:
        for hour in range(LINE):
            world = World(self.LUCK)
            world.hour = hour
            self.assertEqual(self.names(world), [f"{self.FIRST}.a", f"{self.FIRST}.b"])
            world.choose(self.FIRST, world.allowed(self.FIRST)[1])
            # .801 shows this sentence on top.
            self.assertEqual(world.scripted_text(V + "last_result"), world.text(f"{self.FIRST}.b_r"))
            quiet(self, world)

    def test_in_time_after_the_clock_has_closed_the_opening(self) -> None:
        """The window can be answered until noon of the next day, when its default takes the plot."""
        for hour, film in ((h, f) for h in (LINE, 18, 20, NOON - 1) for f in (True, False)):
            world = self.behind_the_film() if film else World(self.LUCK)
            world.until(LINE + 1)
            self.assertEqual((world.screen, V + "call_missed" in world.globals), ([self.FIRST], False))
            world.until(hour + 1)
            world.hour = hour
            world.choose(self.FIRST, world.allowed(self.FIRST)[1])
            quiet(self, world)

    def test_the_line_is_chosen_once(self) -> None:
        for first, line in ((0, "call_missed"), (1, "call_arrived")):
            world = World(self.LUCK)
            world.choose(self.FIRST, world.allowed(self.FIRST)[first])
            before = world.snapshot()
            for option in world.script.events[self.FIRST]["options"]:
                world.run(option["effect"])
            self.assertEqual(world.snapshot(), before)
            self.assertEqual({V + "call_missed", V + "call_arrived"} & world.globals, {V + line})

    def test_time_out_takes_the_plot(self) -> None:
        """The engine takes the first answer when the window times out, and the clock does the same."""
        self.assertEqual(self.names(World(self.LUCK))[0], self.FIRST + ".a")
        world = World(self.LUCK)
        world.until(END)
        self.assertIn(V + "call_missed", world.globals)
        self.assertNotIn(V + "call_arrived", world.globals)

    def test_left_to_the_ai(self) -> None:
        """Germany is picked, then `observe`, at any hour before the answer and under any rule: always the history line."""
        for rule in ("DEFAULT", "MISSED"):
            for film in (True, False):
                for hour in (0, LINE, NOON):
                    if hour == NOON and rule == "MISSED" and not film:
                        continue  # the clock has answered at 11:00, while a player still governed
                    with self.subTest(rule=rule, film=film, hour=hour):
                        world = self.behind_the_film(rule) if film else World(self.LUCK, rule)
                        world.until(hour)
                        world.ai = True
                        world.until(hour + 24)
                        quiet_ai = {V + "call_arrived", V + "plot_aborted"}
                        self.assertEqual(world.globals, quiet_ai)
                        self.assertEqual((world.settled, world.calls), (0, [V + "debt_return_effect"]))
            world = World(self.LUCK, rule)
            world.ai = True
            weights = {o["name"]: o["weight"] for o in world.allowed(self.FIRST)}
            self.assertEqual(weights, {f"{self.FIRST}.a": 1, f"{self.FIRST}.b": 10000})

    def test_rule_too_late(self) -> None:
        self.assertEqual(self.names(World(self.LUCK, "MISSED")), [self.FIRST + ".a"])

    def test_rule_in_time(self) -> None:
        world = World(self.LUCK, "ARRIVED")
        self.assertEqual(world.scripted_text(V + "last_result"), world.text(f"{self.FIRST}.b_r"))
        quiet(self, world)
        self.assertEqual(world.shown, set())
        for closed_by_hand in (True, False):
            world = self.behind_the_film("ARRIVED")
            if closed_by_hand:
                world.run(world.script.scripted(V + "cg_close_effect"))
            else:
                world.until(LINE + 1)
            self.assertEqual((V + "call_arrived" in world.globals, world.shown), (True, set()))
            quiet(self, world)

    def test_the_rule_has_these_answers(self) -> None:
        """Every option the script asks for exists, every text in both languages; the choice is the default."""
        (rule,) = parse_file(MOD / "common/game_rules/DHGE_s38_game_rules.txt")
        self.assertEqual(rule.key, "DHGE_S38_CALL")
        options = [n for n in rule.value if n.key in ("default", "option")]
        self.assertEqual([(n.key, first_scalar(n.value, "name")) for n in options],
                         [("default", "DEFAULT"), ("option", "MISSED"), ("option", "ARRIVED")])
        keys = {strip_quotes(first_scalar(rule.value, "name"))}
        keys |= {strip_quotes(first_scalar(n.value, k)) for n in options for k in ("text", "desc")}
        for language in ("simp_chinese", "english"):
            path = MOD / f"localisation/{language}/DHGE_s38_game_rules_l_{language}.yml"
            self.assertEqual(set(re.findall(r'^ (\w+):0 "[^"]+"', path.read_text(encoding="utf-8-sig"), re.M)), keys)


class Queue(unittest.TestCase):
    def test_advance_never_opens_two(self) -> None:
        """From every position of the queue and every mix of the flags it asks for."""
        flags = [V + x for x in ("focus_column", "outcome_escaped", "goring_yes", "after_silent", "halt_partial")]
        advance = script().scripted(V + "advance_effect")
        for at in range(26):
            for due in range(26):
                for mix in range(1 << len(flags)):
                    world = World(dict.fromkeys((n for d in DATA.dice.values() for n, _ in d), 0.5))
                    world.screen, world.clock = [], []
                    world.flags = {f for i, f in enumerate(flags) if mix >> i & 1}
                    if at >= 11 and flags[1] not in world.flags:
                        world.flags.add(V + "outcome_killed")
                    world.vars |= {V + "at": at, V + "due": due, V + "open": 0}
                    world.run(advance)
                    shown = len(world.screen)
                    self.assertLessEqual(shown, 1)
                    self.assertEqual(shown, int(world.open > 0))
                    if at >= due:
                        self.assertEqual((shown, world.vars[V + "at"]), (0, at))
                    elif not shown:
                        self.assertGreaterEqual(world.vars[V + "at"], due)
                    world.run(advance)
                    self.assertEqual(len(world.screen), shown)

    def test_the_doctors_cost_no_more_than_there_is(self) -> None:
        """The generator's own output, so this holds before the shipped file is written again too."""
        body = parse_text(night_builder.expected()[MOD / "events/DHGE_s38_ger_night.txt"].decode())
        event = next(n.value for n in body if n.key == "country_event" and first_scalar(n.value, "id") == "DHGE_s38_ger.20")
        option = next(o.value for o in get_nodes(event, "option") if first_scalar(o.value, "name") == "DHGE_s38_ger.20.a")
        inner = get_nodes(get_nodes(option, "hidden_effect")[0].value, "if")[0].value
        cost = [n for n in inner if n.key in ("if", "else_if") and "political_power" in str(n.value)]
        self.assertEqual(["if", "else_if"], [n.key for n in cost])
        run = script().effect(cost)
        for before, after in ((50, 35), (15, 0), (14.5, 0), (3, 0), (0, 0), (-8, -8)):
            world = World({})
            world.power = before
            run(world)
            self.assertEqual(after, world.power, before)

    def test_a_skipped_window_keeps_the_note_of_the_board(self) -> None:
        """Only a window that is answered may take the status line over from the last action on the board."""
        advance = script().scripted(V + "advance_effect")
        for note_at, flag, wanted in (
            (22, None, (24, 24)),                   # both windows skipped, the note stays the newest
            (21, None, (24, 21)),                   # already replaced by window 22
            (22, "halt_partial", (23, 23)),         # window 23 skipped, .72 opens
            (22, "outcome_escaped", (22, 22)),      # .27 opens: nothing is closed yet
        ):
            world = World({})
            world.screen, world.clock = [], []
            # Without a result index 23 has no window; every real result has one (.25 .26 .27).
            world.flags = {V + flag} if flag else set()
            world.vars |= {V + "at": 22, V + "due": 24, V + "open": 0, V + "note_at": note_at}
            world.run(advance)
            self.assertEqual((world.vars[V + "at"], world.vars[V + "note_at"]), wanted, (note_at, flag))

    def test_window_layout(self) -> None:
        """Every window can be left: one answer now, one after its hour, and a time-out."""
        for name, event in script().events.items():
            if event["hidden"]:
                continue
            self.assertEqual(event["timeout"], "2", name)
            late = [o for o in event["options"] if o["name"] == V + "ger.late"]
            self.assertEqual(len(late), int(name != EVENT_ID[".90"]), name)


class Files(unittest.TestCase):
    def test_generated_files_are_current(self) -> None:
        for path, text in night_builder.expected().items():
            # A checkout may carry Windows line endings.
            shipped = Path(path).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(shipped, text if isinstance(text, bytes) else text.encode(), path)

    def test_translation(self) -> None:
        """Both languages have the same keys, and the English one asks for the same parts of the text."""
        chinese, english = localisation("simp_chinese"), localisation("english")
        self.assertEqual(list(chinese), list(english))
        for key, text in chinese.items():
            calls = re.compile(r"\[[^\]]*\]")
            self.assertEqual(calls.findall(text), calls.findall(english[key]), key)
            self.assertEqual(text.count("\n"), english[key].count("\n"), key)
            self.assertEqual(sorted(re.findall(r"[+-]\d+", text)), sorted(re.findall(r"[+-]\d+", english[key])), key)
            self.assertNotRegex(english[key], r"[\u3000-\u9fff\uff00-\uffef]", key)

    def test_the_hour_of_the_scene(self) -> None:
        """First line of the paused windows in both languages, and of no other."""
        chinese, english = localisation("simp_chinese"), localisation("english")
        for event in DATA.events:
            day, hour = re.fullmatch(r"9月(\d+)日 (\d+:\d\d)", event["time"]).groups()
            first = [loc[f"{EVENT_ID[event['id']]}.d"].split("\n")[0] for loc in (chinese, english)]
            wanted = [event["time"], f"{day} September, {hour}"]
            if event["id"] in PAUSED:
                self.assertEqual(first, wanted)
            else:
                self.assertFalse(set(first) & set(wanted), event["id"])

    def test_every_key_exists(self) -> None:
        loc, used = script().loc, set()
        for event in script().events.values():
            if not event["hidden"]:
                used |= {event["title"], event["desc"]} | {o["name"] for o in event["options"]}
                used |= {o["tooltip"] for o in event["options"] if o["tooltip"]}
        self.assertEqual(used | script().text_keys - {""}, set(loc))


if __name__ == "__main__":
    unittest.main()
