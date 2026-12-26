"""Prove that the 1933, 1946 and 1950 starts still play the scripts of release v6.4.0.

Every start-date condition is worked out for one start on both sides, then what is left is compared object by
object. Only rewrites that keep the game's behaviour are used. Whatever the tool does not understand stays as text,
so it turns up as a difference and never disappears.

Three things are compared as the player meets them: a text by what is shown for its key, wherever it is written;
the places of the focuses of one file as one difference; and the picture each country sees for each equipment type.

    python -X utf8 tools/dhge_start_gate.py compare [--old DIR] [--new DIR] [--json OUT] [--approved FILE]
    python -X utf8 tools/dhge_start_gate.py explain FILE [OBJECT] --start 1933
    python -X utf8 tools/dhge_start_gate.py rules

Exit codes: 0 clean, 1 unapproved difference or broken rule, 2 the check could not run.

Not covered: new sounds and meshes that replace nothing, and new pictures that v6.4.0 does not name with their full path,
are only counted; pictures and texts the game finds under names of its own making are known only for the forms names_if_inert and loc_names list; a
start condition that is always met may still show as a line in a tooltip; the release builder's own code is not compared.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cached_property, lru_cache
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools._paths import DEFAULT_GAME_DIR  # noqa: E402

OLD = ROOT / "work/start_gate/base_v640"
NEW = ROOT / "mod"
APPROVED = ROOT / "baseline/start_gate_approved.json"
TEMPLATE = "tools/descriptor_template.json"
LAYER = "baseline/assets_base_lock.json"
STUBS = "tools/vanilla_zero_stubs.json"
TAG = "v6.4.0"

STARTS = {"1933": (1933, 1, 1), "1946": (1946, 1, 1), "1950": (1950, 1, 1)}
FOLDERS = ("common", "events", "history", "interface", "localisation", "map")
PICTURES = {".dds", ".png", ".tga", ".jpg", ".ogg", ".wav", ".mesh", ".anim"}
NOT_FROZEN = {".bmp", ".info"}  # in the six folders, but not text the game reads


class CannotRun(Exception):
    """Something the check needs is missing or unreadable."""


# ------------------------------------------------------------------------------------------------ reading

class Node(NamedTuple):
    key: str | None
    op: str | None
    value: str | tuple | None


# The same tokens and tree as tools/pdx_parser.py (a test compares them), without positions and about 30 times faster.
TOKEN = re.compile(r'[ \t\r\n]+|#[^\n]*|("(?:\\.|[^"\\])*"?|[<>!?]=|[{}=<>]|[^ \t\r\n{}#="<>!?]+|.)', re.S)
OPERATORS = frozenset(("<=", ">=", "!=", "?=", "=", "<", ">"))
BOM = b"\xef\xbb\xbf"


def decode(raw: bytes) -> str:
    return raw.removeprefix(BOM).decode("utf-8", errors="replace")


def is_utf8(raw: bytes) -> bool:
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text) if t]


@lru_cache(maxsize=None)
def parse(text: str) -> tuple[Node, ...]:
    toks = tokens(text)
    count, i = len(toks), 0
    current: list = []
    stack: list = []
    while i < count:
        tok = toks[i]
        if tok == "}":
            if stack:
                key, op, parent = stack.pop()
                parent.append(Node(key, op, tuple(current)))
                current = parent
            i += 1
        elif tok == "{":
            stack.append((None, "=", current))
            current = []
            i += 1
        elif tok not in OPERATORS and i + 1 < count and toks[i + 1] in OPERATORS:
            op, value = toks[i + 1], toks[i + 2] if i + 2 < count else None
            if value == "{":
                stack.append((tok, op, current))
                current = []
                i += 3
            elif value is not None and value != "}" and value not in OPERATORS:
                current.append(Node(tok, op, value))
                i += 3
            else:
                current.append(Node(tok, op, None))
                i += 2
        else:
            current.append(Node(tok, None, None))
            i += 1
    while stack:
        key, op, parent = stack.pop()
        parent.append(Node(key, op, tuple(current)))
        current = parent
    return tuple(current)


def braces(text: str) -> tuple[int, int]:
    """Depth at the end of a script and the lowest depth on the way; the parser forgives both."""
    depth = lowest = 0
    for tok in tokens(text):
        depth += {"{": 1, "}": -1}.get(tok, 0)
        lowest = min(lowest, depth)
    return depth, lowest


def unquote(value):
    """Quotes change nothing, except perhaps around an @constant, which may then no longer be replaced by its number."""
    quoted = value and len(value) > 1 and value[0] == '"' == value[-1] and value[1] != "@"
    return value[1:-1] if quoted else value


def as_date(text) -> tuple[int, ...] | None:
    if not re.fullmatch(r"\d+\.\d+\.\d+(\.\d+)?", text or ""):
        return None
    parts = tuple(int(x) for x in text.split("."))
    return parts if len(parts) == 4 else (*parts, 0)


# ------------------------------------------------------------------------------------------------ folding

CHAIN = ("if", "else_if", "else")
CONDITIONS = frozenset("""
limit visible available allow_branch trigger allowed activation cancel_trigger remove_trigger cancel bypass enable
abort enable_reverse can_use can_upgrade_in_field target_trigger target_root_trigger state_trigger
custom_cost_trigger possible allowed_civil_war allowed_to_remove do_effect ai_enabled ai_check ai_check_scope
""".split())
# For these "always met" is the same as not written. It is not for, say, activation (starts a mission) or cancel_trigger.
ABSENT_WHEN_MET = frozenset(("visible", "available", "allow_branch", "trigger", "allowed"))
# Without a trigger that can be met these are never shown.
SHOWN_BY_TRIGGER = frozenset(("option", "desc", "title", "picture", "text"))
WRAPPERS = frozenset(("effect", "immediate", "hidden_effect"))
CERTAIN_SCOPE = re.compile(r"(?!NOT|AND)[A-Z][A-Z0-9]{2}|\d+|ROOT|THIS")
SCOPE = re.compile(CERTAIN_SCOPE.pattern + r"|(FROM|PREV|OWNER|CONTROLLER|CAPITAL)(\.\w+)*|(ROOT|THIS)(\.\w+)+"
                                           r"|(event_target|var|mio|sp):\S+|owner|controller|overlord|capital_scope"
                                           r"|faction_leader")
# Temporary variables and log lines outlive the condition that wrote them, so such a condition is never dropped.
SIDE_EFFECT = re.compile(r"temp_|^meta_|_in_array$|^(any|all)_of(_scopes)?$|^log$|^random")
FLAG_READ = re.compile(r"has_\w+_flag")


def strings(node):
    if isinstance(node, tuple):
        for part in node:
            yield from strings(part)
    elif isinstance(node, str):
        yield node


def raw(node):
    """A block as written, in the shape folded blocks have."""
    key, op, value = node.key, node.op, node.value
    return key, op, unquote(value) if value is None or isinstance(value, str) else tuple(map(raw, value))


def key_of(node) -> str:
    return (node.key or "").lower()


def is_block(node) -> bool:
    return isinstance(node.value, (tuple, list))


def has_loose_else(nodes) -> bool:
    before = ""
    for node in nodes:
        key = key_of(node)
        if key in ("else", "else_if") and before not in ("if", "else_if"):
            return True
        before = key
    return False


def is_plain_arm(node) -> bool:
    if not is_block(node) or node.op != "=" or has_loose_else(node.value):
        return False
    limits = [c for c in node.value if key_of(c) == "limit"]
    return len(limits) == (key_of(node) != "else") and all(map(is_block, limits))


def grouped(nodes):
    """Single nodes, and one list for each if / else_if / else chain that can be worked out.

    An else inside its own if, or one that follows no if, leaves the chains around it as written.
    """
    if has_loose_else(nodes):
        yield from nodes
        return
    chain: list = []
    for node in nodes:
        key = key_of(node)
        if chain and key not in ("else_if", "else"):
            yield from [chain] if all(map(is_plain_arm, chain)) else chain
            chain = []
        if key in CHAIN:
            chain.append(node)
        else:
            yield node
    if chain:
        yield from [chain] if all(map(is_plain_arm, chain)) else chain


class Definitions(NamedTuple):
    triggers: dict[str, list]
    effects: dict[str, list]

    @classmethod
    def read(cls, triggers=(), effects=()):
        found = cls(defaultdict(list), defaultdict(list))
        for table, trees in ((found.triggers, triggers), (found.effects, effects)):
            for nodes in trees:
                for node in nodes:
                    if node.key and is_block(node):
                        table[node.key].append(node.value)
        return found


class Fold:
    """Work out every start-date condition for one start; anything else stays as written.

    Conditions come out as True, False, one (key, operator, value) or ("AND", "=", conditions); effects as a tuple.
    flags: global flags whose state is known. given: conditions known to be met. today: the current date, if known.
    """

    def __init__(self, start, defs=None, flags=None, today=None, given=()):
        self.start = (*start, 12) if len(start) == 3 else start  # bookmarks start at noon
        self.defs = defs or Definitions({}, {})
        self.flags, self.today, self.given = flags or {}, today and (*today, 0)[:4], set(given)
        self.bare = False  # True in the outermost on_startup scope, where no country is set yet
        self._constant: dict = {}
        self._idle: dict = {}
        self._impure: dict = {}

    # -- what is known

    def constant(self, name):
        """Value of a scripted trigger when the start alone decides it."""
        if name not in self._constant:
            self._constant[name] = None  # a trigger that calls itself stays unknown
            bodies = self.defs.triggers.get(name, ())
            result = self.scoped(self.join, bodies[0]) if len(bodies) == 1 else None
            self._constant[name] = result if isinstance(result, bool) else None
        return self._constant[name]

    def idle(self, name) -> bool:
        """A scripted effect that does nothing in this start."""
        slot = (name, self.bare)
        if slot not in self._idle:
            self._idle[slot] = False
            bodies = self.defs.effects[name]
            self._idle[slot] = len(bodies) == 1 and bool(bodies[0]) and not self.effects(bodies[0])
        return self._idle[slot]

    def impure(self, word) -> bool:
        if word not in self._impure:
            self._impure[word] = False
            self._impure[word] = bool(SIDE_EFFECT.search(word)) or any(
                self.impure(w) for body in self.defs.triggers.get(word, ()) for w in strings(body))
        return self._impure[word]

    def pure(self, node) -> bool:
        return not any(map(self.impure, strings(node)))

    def scoped(self, fold, nodes):
        bare, self.bare = self.bare, False
        result = fold(nodes)
        self.bare = bare
        return result

    # -- conditions

    def leaf(self, n):
        key, value = key_of(n), unquote(n.value)
        if key in ("has_start_date", "date") and n.op in ("<", ">"):
            now, then = self.start if key == "has_start_date" else self.today, as_date(value)
            if now and then:
                return now < then if n.op == "<" else now > then
        if n.op == "=" and value in ("yes", "no"):
            if key == "always":
                return value == "yes"
            # Without a country the game cannot evaluate a scripted trigger, whatever it says.
            if n.key in self.defs.triggers and not self.bare:
                known = self.constant(n.key)
                if known is not None:
                    return known == (value == "yes")
        if n.op == "=" and FLAG_READ.fullmatch(key) and value in self.flags:
            return self.flags[value]
        return n.key, n.op, value

    def conditions(self, nodes) -> list:
        return [self.trigger_chain(x) if isinstance(x, list) else self.condition(x) for x in grouped(nodes)]

    def condition(self, n):
        if not is_block(n):
            return self.leaf(n)
        key = key_of(n)
        if raw(n) in self.given:
            return True
        if n.op != "=" or not n.value or key in CHAIN:
            return raw(n)
        if key == "and":
            return self.join(n.value)
        if key in ("or", "not"):
            return self.alternatives(key, n.value)
        if key == "count_triggers":  # counts its children one by one
            return n.key, "=", tuple(self.conditions(n.value))
        if key == "hidden_trigger":
            inner = self.join(n.value)
            return inner if isinstance(inner, bool) else (n.key, "=", inner)
        if FLAG_READ.fullmatch(key):
            name = next((unquote(c.value) for c in n.value if c.key == "flag" and not is_block(c)), None)
            return False if self.flags.get(name) is False else raw(n)
        if key.startswith(("any_", "all_")) and not SIDE_EFFECT.search(key):
            inner = self.scoped(self.join, n.value)
            # any_* still needs something to look at, and all_* is met when there is nothing.
            return inner if inner is key.startswith("all_") else (n.key, "=", inner)
        if SCOPE.fullmatch(n.key or ""):
            inner = self.scoped(self.join, n.value)
            if inner is False or (inner is True and CERTAIN_SCOPE.fullmatch(n.key)):
                return inner
            return n.key, "=", inner
        return raw(n)

    def alternatives(self, key, nodes):
        parts = []
        for p in self.conditions(nodes):
            if p is True:
                if all(map(self.pure, parts)):
                    return key == "or"
                parts.append(p)
                break
            if p is not False:
                parts.append(p)
        if not parts:
            return key == "not"
        return parts[0] if key == "or" and len(parts) == 1 else (key.upper(), "=", tuple(parts))

    def join(self, nodes):
        """True, False, one condition, or ("AND", ...)."""
        parts: list = []
        for p in self.conditions(nodes):
            if p is False:
                if all(map(self.pure, parts)):
                    return False
                parts.append(p)
                break
            if p is not True:
                parts += p[2] if p[0] == "AND" else [p]
        return True if not parts else parts[0] if len(parts) == 1 else ("AND", "=", tuple(parts))

    def chain(self, arms, fold, nothing):
        """Arms that can still run, as (word, limit, body). The last one is dropped while it changes nothing."""
        alive: list = []
        for arm in arms:
            limit = next((c for c in arm.value if key_of(c) == "limit"), None)
            test = self.join(limit.value) if limit else True
            if test is False:
                continue
            body = fold([c for c in arm.value if c is not limit])
            word = "else" if test is True else "else_if" if alive else "if"
            alive.append((word, test, body))
            if test is True:
                break
        while alive and alive[-1][2] == nothing and self.pure(alive[-1][1]):
            alive.pop()
        return alive

    @staticmethod
    def chain_node(alive):
        return "if_chain", "=", tuple((word, "=", (test, body)) for word, test, body in alive)

    def trigger_chain(self, arms):
        alive = self.chain(arms, self.join, True)  # a chain in which no limit is met counts as met
        if not alive:
            return True
        return alive[0][2] if alive[0][0] == "else" else self.chain_node(alive)

    # -- effects and everything else

    def effects(self, nodes, dated=False) -> tuple:
        # On a mission, available is the goal: always true would complete it at once.
        mission = any(key_of(n) == "days_mission_timeout" for n in nodes)
        out: list = []
        for item in grouped(nodes):
            if isinstance(item, list):
                alive = self.chain(item, self.effects, ())
                if alive:
                    out += alive[0][2] if alive[0][0] == "else" else [self.chain_node(alive)]
            elif not is_block(item):
                if not (item.op == "=" and item.value == "yes" and item.key in self.defs.effects and self.idle(item.key)):
                    out.append(raw(item))
            else:
                out += self.block(item, mission, dated)
        return tuple(out)

    def block(self, n, mission, dated) -> tuple:
        key = key_of(n)
        if (n.op != "=" or not n.value or key in CHAIN or key in ("or", "and", "not", "count_triggers")
                or key.startswith(("any_", "all_", "meta_"))):
            return (raw(n),)
        if dated and as_date(key):
            # A dated history block runs only if its day has come when the game starts.
            body = self.effects(n.value) if as_date(key) <= self.start else ()
            return ((n.key, "=", body),) if body else ()
        if key in CONDITIONS:
            test = self.join(n.value)
            drop = test is True and key in ABSENT_WHEN_MET and not (mission and key == "available")
            return () if drop else ((n.key, "=", test),)
        if key == "modifier" and any(c.key in ("factor", "add") for c in n.value):
            return self.weight(n)
        if key == "random_list":  # an empty entry still takes its share of the draw
            return ((n.key, "=", tuple((c.key, c.op, self.effects(c.value)) if is_block(c) else raw(c) for c in n.value)),)
        if key.startswith(("every_", "random_")) and key != "random_events":
            return self.loop(n)
        scope = bool(SCOPE.fullmatch(n.key or ""))
        body = self.scoped(self.effects, n.value) if scope else self.effects(n.value)
        if not body and (scope or key in WRAPPERS):
            return ()
        if key in SHOWN_BY_TRIGGER and ("trigger", "=", False) in body:
            return ()
        return ((n.key, "=", body),)

    def weight(self, n) -> tuple:
        numbers = tuple(raw(c) for c in n.value if c.key in ("factor", "add"))
        test = self.join([c for c in n.value if c.key not in ("factor", "add")])
        return () if test is False else ((n.key, "=", numbers if test is True else (*numbers, test)),)

    def loop(self, n) -> tuple:
        limits = [c for c in n.value if key_of(c) == "limit"]
        if len(limits) > 1 or not all(map(is_block, limits)):
            return (raw(n),)
        test = self.scoped(self.join, limits[0].value) if limits else True
        rest = [c for c in n.value if c not in limits]
        # A random_* effect draws a random number even when nothing comes of it.
        draws = key_of(n).startswith("random_") or any(c.key == "random_select_amount" for c in rest)
        body = () if test is False else self.scoped(self.effects, rest)
        if not body and not draws and self.pure(test):
            return ()
        return ((n.key, "=", body if test is True else (("limit", "=", test), *body)),)

    # -- whole files

    def file(self, rel: str, nodes) -> tuple:
        area = "/".join(rel.split("/")[:2])
        if area == "common/scripted_triggers":
            return tuple((n.key, n.op, self.join(n.value)) if is_block(n) else raw(n) for n in nodes)
        if area == "common/on_actions":
            return tuple(y for n in nodes for y in self.on_actions(n))
        if area == "common/scripted_guis":
            return tuple(y for n in nodes for y in self.scripted_gui(n))
        if area == "history/countries":
            return self.effects(nodes, dated=True)
        if area == "history/states":
            return tuple((n.key, n.op, tuple((c.key, c.op, self.effects(c.value, dated=True))
                                             if c.key == "history" and is_block(c) else raw(c) for c in n.value))
                         if n.key == "state" and is_block(n) else raw(n) for n in nodes)
        return self.effects(nodes)

    def on_actions(self, n) -> tuple:
        if key_of(n) != "on_actions" or not is_block(n):
            return (raw(n),)
        hooks = []
        for hook in n.value:
            if not is_block(hook) or not hook.value:
                hooks.append(raw(hook))
                continue
            self.bare = key_of(hook) == "on_startup"
            body = self.effects(hook.value)
            self.bare = False
            if body:
                hooks.append((hook.key, hook.op, body))
        return ((n.key, n.op, tuple(hooks)),)

    def scripted_gui(self, n) -> tuple:
        if key_of(n) != "scripted_gui" or not is_block(n):
            return (raw(n),)
        windows = []
        for window in n.value:
            if not is_block(window):
                windows.append(raw(window))
                continue
            parts: list = []
            for c in window.value:
                if c.key == "triggers" and is_block(c):
                    parts.append((c.key, c.op, tuple((t.key, t.op, self.join(t.value)) if is_block(t) else raw(t)
                                                     for t in c.value)))
                else:
                    parts += self.effects([c])
            windows.append((window.key, window.op, tuple(parts)))
        return ((n.key, n.op, tuple(windows)),)


# ------------------------------------------------------------------------------------------------ packages

LETTER = rb"[\w\x80-\xff]"
WORD = re.compile(LETTER + rb"+(?:[.-]" + LETTER + rb"+)*")
GAP = re.compile(rb"\[[^\]\s]*\]|@[\w.:^]+")  # what the game fills in: [ROOT.GetTag] or @PREV
BUILT_NAME = re.compile(rb"(?<![\w\x80-\xff.\]-])[\w\x80-\xff.-]*(?:(?:" + GAP.pattern + rb")[\w\x80-\xff.-]*)+")
SCRIPTS = {".txt", ".gui", ".gfx"}


def split_words(raw_text: bytes) -> set[bytes]:
    found = set(WORD.findall(raw_text))
    found |= {part for word in found if b"-" in word for part in word.split(b"-")}
    return found | {part for word in found if b"." in word for part in word.split(b".")}


def fits(name: bytes, fixed: tuple[bytes, ...], filling) -> bool:
    """Whether the gaps between the fixed parts of a built name can be filled so that they give this name."""
    if not name.startswith(fixed[0]):
        return False
    rest = name[len(fixed[0]):]
    if len(fixed) == 1:
        return not rest
    return any(filling(rest[:i]) and fits(rest[i:], fixed[1:], filling) for i in range(1, len(rest) + 1))


class Names:
    """The words of some texts, and the names those texts put together at run time, such as start_owner_@PREV."""

    def __init__(self):
        self.words: set[bytes] = set()
        self.built: set[tuple[bytes, ...]] = set()

    def add(self, text: bytes, built=True):
        text = text.lower()
        self.words |= split_words(text)
        if built and (b"[" in text or b"@" in text):
            names = (tuple(GAP.split(name)) for name in BUILT_NAME.findall(text))
            # Fixed parts of a letter or less would fit every name there is.
            self.built |= {fixed for fixed in names if any(re.search(rb"[a-z0-9]{2}", part) for part in fixed)}

    def fills(self, part: bytes) -> bool:
        return part.isdigit() or part in self.words

    def has(self, name: str, filling=None) -> bool:
        """filling: what may stand in a gap; without it, only a number or a word of the same texts."""
        raw_name = name.encode("utf-8").lower()
        return (all(word in self.words for word in WORD.findall(raw_name))
                or any(fits(raw_name, fixed, filling or self.fills) for fixed in self.built))


@lru_cache(maxsize=None)
def holds(source: Path | bytes, word: bytes) -> bool:
    return word in (source if isinstance(source, bytes) else source.read_bytes())


class Package:
    """The files of one side: relative path -> file on disk or bytes."""

    def __init__(self, files: dict[str, Path | bytes]):
        self.files = files
        self._folds: dict = {}
        self._rules: dict = {}
        self._texts: dict[str, list] = {}
        self._text_rows: dict = {}
        self._pictures: dict = {}

    @classmethod
    def of(cls, *folders: Path) -> Package:
        """Later folders replace files of earlier ones, as a mod overlay does."""
        files: dict = {}
        for folder in folders:
            files |= {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob("*")) if p.is_file()}
        return cls(files)

    def but(self, changes: dict[str, bytes | None]) -> Package:
        """The same package with some files replaced, added, or (None) removed."""
        files = {k: v for k, v in (self.files | changes).items() if v is not None}
        other = Package(files)
        if not any(rel.startswith("common/scripted_") for rel in changes):
            other.defs, other.start_triggers = self.defs, self.start_triggers
            other._folds = {k: v for k, v in self._folds.items() if k[0] not in changes}
            other._rules = {rule: v for rule, v in self._rules.items() if not any(rel.startswith(rule.folders) for rel in changes)}
        if not any(map(is_text_file, changes)):
            other.texts, other._text_rows = self.texts, self._text_rows
        other._texts = {rel: v for rel, v in self._texts.items() if rel not in changes}
        if not any(rel.startswith(PICTURE_SOURCES) for rel in changes):
            other._pictures = self._pictures
        return other

    def read(self, rel: str) -> bytes:
        source = self.files[rel]
        return source if isinstance(source, bytes) else source.read_bytes()

    def nodes(self, rel: str) -> tuple:
        return parse(decode(self.read(rel)))

    def under(self, *folders: str) -> list[str]:
        return [rel for rel in self.files if rel.startswith(tuple(f + "/" for f in folders)) and rel.endswith(".txt")]

    @cached_property
    def defs(self) -> Definitions:
        return Definitions.read(*([self.nodes(rel) for rel in self.under(f"common/scripted_{kind}")]
                                  for kind in ("triggers", "effects")))

    @cached_property
    def start_triggers(self) -> set[str]:
        """Every scripted trigger that asks for the start date, itself or through another one."""
        words = {name: set(strings(tuple(bodies))) for name, bodies in self.defs.triggers.items()}
        found = {name for name, used in words.items() if "has_start_date" in used}
        while more := {name for name, used in words.items() if name not in found and used & found}:
            found |= more
        return found

    def texts_of(self, rel: str) -> list[tuple[Slot, str]]:
        if rel not in self._texts:
            self._texts[rel] = texts_in(rel, self.read(rel))
        return self._texts[rel]

    @cached_property
    def texts(self) -> dict[Slot, list[tuple[str, str]]]:
        """Language and key -> every (file, text) for it."""
        found = defaultdict(list)
        for rel in filter(is_text_file, self.files):
            for slot, value in self.texts_of(rel):
                found[slot].append((rel, value))
        return dict(found)

    @cached_property
    def named_pictures(self) -> set[str]:
        """Every picture that a script or an interface file writes with its path."""
        found = set()
        for rel in self.files:
            if in_folders(rel) and Path(rel).suffix in SCRIPTS:
                found |= {picture_path(hit[1] or hit[2]) for hit in PICTURE_PATH.finditer(decode(self.read(rel)))}
        return found

    def pictures(self, game: Path | None) -> Pictures:
        if game not in self._pictures:
            self._pictures[game] = Pictures.of(self, game)
        return self._pictures[game]

    def holding(self, word: bytes, *folders: str) -> list[str]:
        return [rel for rel in self.under(*folders) if holds(self.files[rel], word)]

    @cached_property
    def names(self) -> Names:
        found = Names()
        for rel in self.files:
            if in_folders(rel):
                found.add(self.read(rel), built=not rel.startswith("localisation/"))
        return found

    def folded(self, rel: str, start: str, dead: frozenset) -> tuple:
        slot = (rel, start, dead)
        if slot not in self._folds:
            folder = self._folds.get((None, start, dead))
            if folder is None:
                folder = self._folds[None, start, dead] = Fold(STARTS[start], self.defs, dict.fromkeys(dead, False))
            self._folds[slot] = folder.file(rel, self.nodes(rel))
        return self._folds[slot]


# ------------------------------------------------------------------------------------------------ objects

CONTAINERS = frozenset("on_actions focus_tree characters opinion_modifiers spritetypes guitypes technologies equipments "
                       "scripted_gui bookmarks".split())
EVENTS = frozenset("country_event news_event state_event unit_leader_event operative_leader_event".split())
WHOLE = "(file)"


def field(node, name):
    value = node[2] if isinstance(node[2], tuple) else ()
    return next((c[2] for c in value if isinstance(c, tuple) and len(c) == 3 and c[0] == name), None)


def label(node) -> str:
    for name in ("id", "name"):
        if isinstance(field(node, name), str):
            return field(node, name)
    return f"{node[0]} = {node[2]}" if isinstance(node[2], str) else str(node[0])


def objects(rel: str, folded: tuple) -> dict[str, tuple]:
    """Named pieces of a file in file order. History files are one piece: their statements run in order."""
    if rel.startswith("history/"):
        return {WHOLE: (WHOLE, "=", folded)} if folded else {}
    area = "/".join(rel.split("/")[:2])
    found: dict = {}

    def add(name, node):
        copies = sum(1 for n in found if n == name or n.startswith(name + " #"))
        found[f"{name} #{copies + 1}" if copies else name] = node

    def unpack(node, prefix, depth):
        rest = tuple(c for c in node[2] if not isinstance(c[2], tuple))
        if rest:
            add(prefix, (node[0], node[1], rest))
        for child in node[2]:
            if isinstance(child[2], tuple):
                if depth > 1:
                    unpack(child, f"{prefix}/{child[0]}", depth - 1)
                else:
                    add(f"{prefix}/{label(child)}", child)

    for node in folded:
        key = str(node[0]).lower()
        in_decisions = area == "common/decisions" and rel.count("/") == 2
        if isinstance(node[2], tuple) and (key in CONTAINERS or key == "ideas" or in_decisions):
            unpack(node, label(node) if key == "focus_tree" else str(node[0]), 2 if key == "ideas" else 1)
        else:
            add(label(node) if key != "none" else f"value {node[0]}", node)
    return found


def is_closed(rel: str, node) -> bool:
    """Whether the condition that opens an object of this kind is never met. Elsewhere the same key means little:
    a mission starts by its activation even while it is not visible."""
    def never(*keys):
        return any(field(node, key) is False for key in keys)
    area = "/".join(rel.split("/")[:2])
    if area == "common/scripted_guis":
        return never("visible") and ("ai_weights" not in set(strings(node)) or never("ai_enabled", "ai_check"))
    if never("allowed"):
        return True
    if area in ("common/ai_strategy", "common/ai_strategy_plans"):
        return never("enable")
    if field(node, "days_mission_timeout") is None:
        return never("visible")
    if field(node, "selectable_mission") == "yes":  # taken like a decision, or started by its activation
        return never("visible") and field(node, "activation") in (None, False)
    return never("activation")


def names_if_inert(rel: str, name: str, node) -> tuple[str, ...] | None:
    """The names by which alone a new object can take effect, or None if it acts by itself."""
    area, key = "/".join(rel.split("/")[:2]), str(node[0]).lower()
    if area in ("common/scripted_triggers", "common/scripted_effects", "common/dynamic_modifiers"):
        return (node[0],) if isinstance(node[2], (tuple, bool)) else None
    if rel.startswith("events/"):
        if key == "add_namespace":
            return (node[2],)
        quiet = field(node, "is_triggered_only") == "yes" or field(node, "trigger") is False
        return (label(node),) if key in EVENTS and quiet else None
    if area == "common/ideas":
        return (node[0],) if name.lower().startswith(("ideas/country/", "ideas/hidden_ideas/")) else None
    if name.startswith(("characters/", "opinion_modifiers/")) or key == "defined_text":
        return (label(node) if key == "defined_text" else node[0],)
    if area in ("common/decisions", "common/scripted_guis", "common/ai_strategy", "common/ai_strategy_plans"):
        return (node[0],) if is_closed(rel, node) else None
    if area == "history/units":
        return (Path(rel).stem,)
    if key in ("spritetype", "frameanimatedspritetype") and name.lower().startswith("spritetypes/"):
        # The game also looks pictures up by the name of the idea, focus or decision they belong to, and one with
        # a country tag comes before the general one: GFX_ITA_x before GFX_x.
        sprite = label(node)
        prefixes = ("GFX_", "GFX_idea_", "GFX_decision_", "GFX_decision_category_", "GFX_technology_", "GFX_objective_")
        return (sprite, re.sub(r"^GFX_[A-Z][A-Z0-9]{2}_", "GFX_", sprite), *(sprite.removeprefix(p) for p in prefixes))
    return None


# ------------------------------------------------------------------------------------------------ focus places

FOCUSES = frozenset(("focus", "shared_focus", "joint_focus"))
PLACE = frozenset(("x", "y", "relative_position_id", "offset"))  # where a focus stands in its tree, and nothing else


def is_place(child) -> bool:
    return isinstance(child, tuple) and len(child) == 3 and child[0] in PLACE


def places(rel: str, node) -> tuple:
    """What a focus says about its place in the tree."""
    if (rel.startswith("common/national_focus/") and isinstance(node, tuple) and str(node[0]).lower() in FOCUSES
            and isinstance(node[2], tuple)):
        return tuple(filter(is_place, node[2]))
    return ()


def with_places(node, model: tuple):
    """The same focus at the places of another one, so that what is left are the differences in its content.
    model: the children of that other focus; a place this focus does not have goes where the other one has it."""
    left, children = list(filter(is_place, model)), []
    for child in node[2]:
        if is_place(child):
            child = next((w for w in left if w[0] == child[0]), None)
            if child is None:
                continue
            left.remove(child)
        children.append(child)
    for child in left:
        children.insert(model.index(child), child)
    return node[0], node[1], tuple(children)


def same_content(a, b) -> bool:
    """Two focuses that differ at most in their places."""
    return with_places(a, ()) == with_places(b, ())


def places_text(moved, side: int) -> str:
    """One line for each focus that moved; first the ones whose parent or offset changed, not only x or y."""
    def deep(entry):
        return [c for c in entry[1] if c[0] in ("relative_position_id", "offset")] != [c for c in entry[2] if c[0] in ("relative_position_id", "offset")]
    return "\n".join(f"{m[0]}: " + " ".join(line.strip() for line in render(m[side])) for m in sorted(moved, key=lambda m: not deep(m)))


# ------------------------------------------------------------------------------------------------ equipment pictures

PICTURE_SOURCES = ("interface/", "common/units/equipment/", "common/technologies/", "common/country_tags/", "common/countries/")
OTHERS = "(all others)"
PICTURE_PATH = re.compile(r'"([^"\n]+\.(?:dds|tga|png|jpg))"|([^\s"={}]+\.(?:dds|tga|png|jpg))', re.I)


def picture_path(rel: str) -> str:
    """The game does not mind upper case, the kind of slash, or .tga where the file is .dds."""
    return re.sub(r"[\\/]+", "/", rel).lower().rpartition(".")[0]


def sprites_in(nodes) -> list[tuple[str, str]]:
    """The equipment-sized pictures a .gfx file names: name -> texture, and whatever else the sprite says."""
    found = []
    for group in filter(is_block, nodes):
        for sprite in filter(is_block, group.value):
            fields = {key_of(c): unquote(c.value) for c in sprite.value if isinstance(c.value, str)}
            name = fields.get("name", "")
            if name.startswith("GFX_") and name.endswith("_medium"):
                texture = re.sub(r"[\\/]+", "/", fields.get("texturefile", "(no texture)"))
                more = [] if key_of(sprite) == "spritetype" else [key_of(sprite)]
                more += [" ".join(" ".join(render(raw(c))).split()) for c in sprite.value if key_of(c) not in ("name", "texturefile")]
                found.append((name, f"{texture} ({'; '.join(more)})" if more else texture))
    return found


@lru_cache(maxsize=None)
def game_sprites(game: Path) -> dict[str, list[tuple[str, str]]]:
    files = {p.relative_to(game).as_posix(): p for p in sorted((game / "interface").rglob("*.gfx"))}
    return {rel: sprites_in(parse(decode(path.read_bytes()))) for rel, path in files.items()}


class Pictures(NamedTuple):
    """Which picture the designer, production and logistics lists show for an equipment type."""
    sprites: dict[str, set[str]]
    types: dict[str, dict[str, str]]     # equipment type -> archetype, parent, is_archetype
    unlocks: dict[str, set[str]]         # equipment type -> technologies
    parents: dict[str, str]              # technology listed under sub_technologies -> the one that lists it
    countries: dict[str, str]            # tag -> its graphical_culture_2d
    known: dict                          # answers of shown()

    @classmethod
    def of(cls, package: Package, game: Path | None) -> Pictures:
        sprites, types, unlocks, parents, countries = defaultdict(set), {}, defaultdict(set), {}, {}
        covered = {rel.lower() for rel in package.files}
        named = [sprite for rel in package.files if rel.startswith("interface/") and rel.endswith(".gfx")
                 for sprite in sprites_in(package.nodes(rel))]
        if game:
            named += [s for rel, found in game_sprites(game).items() if rel.lower() not in covered for s in found]
        for name, texture in named:
            sprites[name].add(texture)
        for rel in package.under("common/units/equipment"):
            for group in (n for n in package.nodes(rel) if key_of(n) == "equipments" and is_block(n)):
                for node in filter(is_block, group.value):
                    fields = types[node.key] = {key_of(c): unquote(c.value) for c in node.value if isinstance(c.value, str)}
                    for listed in (c for c in node.value if key_of(c) == "type" and is_block(c)):
                        fields["type"] = " ".join(unquote(entry.key) for entry in listed.value if entry.key)
        for rel in package.under("common/technologies"):
            for group in filter(is_block, package.nodes(rel)):
                for tech in filter(is_block, group.value):
                    for listed in filter(is_block, tech.value):
                        for entry in listed.value if key_of(listed) == "enable_equipments" else ():
                            unlocks[unquote(entry.key)].add(tech.key)
                        for entry in listed.value if key_of(listed) == "sub_technologies" else ():
                            parents.setdefault(unquote(entry.key), tech.key)
        folder = {rel.lower(): rel for rel in package.under("common/countries")}
        for rel in package.under("common/country_tags"):
            for node in package.nodes(rel):
                if re.fullmatch("[A-Z][A-Z0-9]{2}", node.key or "") and isinstance(node.value, str):
                    home = folder.get(f"common/{unquote(node.value)}".lower())
                    culture = (unquote(n.value) for n in (package.nodes(home) if home else ()) if key_of(n) == "graphical_culture_2d")
                    countries.setdefault(node.key, next(culture, "") or "")
        return cls(dict(sprites), types, dict(unlocks), parents, countries, {})

    def shown(self, kind: str, tag: str) -> str:
        slot = kind, tag, self.countries.get(tag, "")
        if slot not in self.known:
            self.known[slot] = self.look_up(*slot)
        return self.known[slot]

    def look_up(self, kind: str, tag: str, culture: str) -> str:
        """As read from hoi4.exe 1.20.2: the type and its archetype; for each of them, if exactly one technology unlocks it,
        that technology and the one it is a sub-technology of; then the same for the parent type. Only pictures of
        technologies are also looked for by culture. A type without a picture keeps the one the list row showed before.
        For capital ships each name is first tried with _capital."""
        seen = set()
        own = self.types.get(kind, {})
        capital = any("capital_ship" in fields.get("type", "").split() for fields in (own, self.types.get(own.get("archetype"), {})))
        endings = ("_capital_medium", "_medium") if capital else ("_medium",)
        while kind in self.types and kind not in seen:
            seen.add(kind)
            names = [n for n in (kind, self.types[kind].get("archetype")) if n]
            techs = [next(iter(t)) for t in (self.unlocks.get(n, ()) for n in names) if len(t) == 1]
            tries = [(name + end, (tag, "")) for end in endings for name in names]
            tries += [(name + end, (tag, culture, "")) for tech in techs for name in (tech, self.parents.get(tech)) if name for end in endings]
            for name, owners in tries:
                for sprite in (f"GFX_{owner}_{name}" if owner else f"GFX_{name}" for owner in owners):
                    if sprite in self.sprites:
                        return " or ".join(sorted(self.sprites[sprite]))
            kind = self.types[kind].get("parent")
        return "(none)"


def picture_differences(old: Pictures, new: Pictures):
    """(equipment type, old pictures, new pictures) with the countries that see each of them.
    A country that is not named sees the same as all others, or nothing changed for it."""
    for kind, fields in old.types.items():
        if fields.get("is_archetype") == "yes" or kind not in new.types:  # a type that is gone shows up in the scripts
            continue
        before, after = defaultdict(list), defaultdict(list)
        rest = old.shown(kind, OTHERS), new.shown(kind, OTHERS)
        for tag in (*sorted(old.countries), OTHERS):
            a, b = pair = old.shown(kind, tag), new.shown(kind, tag)
            if a != b and pair != rest or rest[0] != rest[1] and (pair != rest or tag == OTHERS):
                before[a].append(tag)
                after[b].append(tag)
        if before:
            yield kind, *("\n".join(f"{texture}: {' '.join(seen)}" for texture, seen in sorted(side.items())) for side in (before, after))


# ------------------------------------------------------------------------------------------------ comparing

Slot = tuple[str, str]  # language and key of a text
LOC_LINE = re.compile(r'\s*([^\s:#"]+):\d*\s*(".*)')
LANGUAGE = re.compile(r"\s*(l_\w+):\s*(#.*)?")
TEXT_CALLS = re.compile(r"\[[^\]]*\]|\$[^$]*\$")  # what a text takes from scripts or from another text


def language(text: str) -> str | None:
    """The language named by the first line of a text file. Texts above that line would belong to none."""
    first = next((line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")), "")
    header = LANGUAGE.fullmatch(first)
    return header and header[1]


def is_text_file(rel: str) -> bool:
    return rel.startswith("localisation/") and rel.endswith(".yml")


def texts_in(rel: str, data: bytes) -> list[tuple[Slot, str]]:
    """Every text of a file, for the language line above it. A line that cannot be read is a key without a text.
    Where the game may not read a text, that is said behind it, so that no approval of the file's fault covers it."""
    text = decode(data)
    header = language(text)
    spoken = header or "l_" + rel.split("/")[1]
    good = header and data.startswith(BOM) and is_utf8(data)
    found = []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if other := LANGUAGE.fullmatch(line):
            spoken = other[1]
        elif hit := LOC_LINE.fullmatch(line.rstrip()):
            fits_name = good and rel.endswith(f"_{spoken}.yml")
            found.append(((spoken, hit[1]), hit[2] + ("" if fits_name else " (in a file whose BOM, UTF-8, language line or name is wrong)")))
        else:
            found.append(((spoken, line.strip()), ""))
    return found


@lru_cache(maxsize=None)
def game_texts(game: Path) -> dict[str, list[tuple[Slot, str]]]:
    """The game's own texts in the languages of the mod: path in lower case -> its texts."""
    files = {p.relative_to(game).as_posix(): p for folder in ("english", "simp_chinese")
             for p in sorted((game / "localisation" / folder).rglob("*.yml"))}
    return {rel.lower(): texts_in(rel, path.read_bytes()) for rel, path in files.items()}


@lru_cache(maxsize=None)
def game_text_index(game: Path) -> dict[Slot, list[tuple[str, str]]]:
    found = defaultdict(list)
    for rel, texts in game_texts(game).items():
        for slot, value in texts:
            found[slot].append((rel, value))
    return dict(found)


def shown_text(written: list[tuple[str, str]]) -> str | None:
    """Files in a replace folder win. If the texts that count do not agree, all of them are named instead of guessing."""
    counting = [w for w in written if "/replace/" in w[0]] or written
    if len({value for _rel, value in counting}) > 1:
        return "\n".join(f"{rel}: {value}" for rel, value in sorted(counting, key=lambda w: w[0]))
    return counting[0][1] if counting else None


def loc_names(key: str) -> set[str]:
    """A text belongs to its key and, with a usual ending, to the object it describes."""
    return {key, *(key.removesuffix(e) for e in ("_desc", "_short", "_DEF", "_ADJ", "_name", "_tt", ".t", ".d"))}


def digest(node) -> str:
    return "absent" if node is None else hashlib.sha256(repr(node).encode("utf-8")).hexdigest()


def render(node, depth=0) -> list[str]:
    tab = "\t" * depth
    if node is None:
        return []
    if isinstance(node, bool):
        return [f"{tab}always = {'yes' if node else 'no'}"]
    if isinstance(node, str):
        return [tab + line for line in node.splitlines()]
    if not node or not (node[0] is None or isinstance(node[0], str)):
        return [line for part in node for line in render(part, depth)]
    key, op, value = node
    if isinstance(value, (tuple, bool)):
        return [f"{tab}{key or ''} {op} {{", *render(value, depth + 1), tab + "}"]
    return [tab + " ".join(x for x in (key, op, value) if x is not None)]


def text_diff(old, new, context=2) -> list[str]:
    if isinstance(old, str) and isinstance(new, str):  # one line for each name on both sides: old and new in pairs
        pairs = list(zip(old.splitlines(), new.splitlines()))
        if len(pairs) == len(old.splitlines()) == len(new.splitlines()) > 1 and all(
                ": " in a and a.partition(": ")[0] == b.partition(": ")[0] for a, b in pairs):
            return ["@@ line by line @@", *(sign + line for a, b in pairs if a != b for sign, line in (("-", a), ("+", b)))]
    return list(difflib.unified_diff(render(old), render(new), "v6.4.0", "now", lineterm="", n=context))[2:]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Difference(NamedTuple):
    file: str
    object: str
    kind: str
    start: str
    old: object
    new: object


@lru_cache(maxsize=None)
def same_file(a: Path, b: Path) -> bool:
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def in_folders(rel: str) -> bool:
    return rel.startswith(tuple(f + "/" for f in FOLDERS)) and Path(rel).suffix.lower() not in PICTURES


class Inventory(NamedTuple):
    changed: list[str]
    new: list[str]
    removed: list[str]
    pictures: list[str]  # new pictures and sounds; only checked for what they replace


def blob(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def is_released(data: bytes, sha: str) -> bool:
    return blob(data) == sha or blob(data.replace(b"\r\n", b"\n")) == sha  # git may store LF for a CRLF file


def inventory(old: Package, new: Package, released: dict[str, str]) -> Inventory:
    """Whole tree against v6.4.0. released: the files of mod/ in that release and their git hashes."""
    changed, added, pictures = [], [], []
    lower = {rel.lower(): rel for rel in (*old.files, *released)}
    unknown = [rel for rel in new.files if rel not in old.files]
    with ThreadPoolExecutor(6) as pool:
        intact = dict(zip(unknown, pool.map(lambda r: r in released and is_released(new.read(r), released[r]), unknown)))
    for rel, source in new.files.items():
        before = old.files.get(rel)
        if before is None and lower.get(rel.lower(), rel) != rel:
            raise CannotRun(f"{rel} differs from {lower[rel.lower()]} only in upper and lower case")
        if before is not None:
            both_on_disk = isinstance(source, Path) and isinstance(before, Path)
            if source is not before and not (same_file(before, source) if both_on_disk else old.read(rel) == new.read(rel)):
                changed.append(rel)
        elif rel in released:
            if not intact[rel]:
                changed.append(rel)
        elif Path(rel).suffix.lower() in PICTURES:
            pictures.append(rel)
        else:
            added.append(rel)
    return Inventory(sorted(changed), sorted(added), sorted((set(released) | set(old.files)) - set(new.files)), pictures)


class Comparison:
    """All differences between two packages for the three old starts.

    layer: files of the Darkest Hour base that the release puts below mod/, path -> SHA-256.
    """

    def __init__(self, old: Package, new: Package, released=None, game: Path | None = None, replace_paths=(), layer=None):
        self.old, self.new, self.game, self.replace_paths = old, new, game, set(replace_paths)
        self.files = inventory(old, new, released or {})
        self.found: list[Difference] = []
        self.inert: dict[str, int] = {}
        self.live: list[Names] = []  # for each start the names in everything that is new or changed there
        self.scripts = [rel for rel in (*self.files.changed, *self.files.new)
                        if in_folders(rel) and not rel.startswith("map/") and Path(rel).suffix in SCRIPTS]
        for start in STARTS:
            self.compare_scripts(start)
        base = {rel.lower(): sha for rel, sha in (layer or {}).items()}
        moved = set()  # from the base layer into mod/, unchanged
        for rel in (*self.files.new, *self.files.pictures):
            before, after = base.get(rel.lower()), sha256(new.read(rel))
            if before == after:
                moved.add(rel)
            elif before:
                self.everywhere(rel, WHOLE, "replaces a file of the base layer", before, after)
            elif game and (game / rel).is_file() and rel.rpartition("/")[0] not in self.replace_paths:
                self.everywhere(rel, WHOLE, "replaces a file of the game", None, after)
            elif rel in self.files.pictures and picture_path(rel) in old.named_pictures:
                self.everywhere(rel, WHOLE, "fills a missing picture", None, after)
        for rel in (*self.files.changed, *self.files.new):
            if rel not in moved:
                self.compare_file(rel)
        for rel in self.files.removed:
            if not is_text_file(rel):  # its texts are looked for in all files
                self.everywhere(rel, WHOLE, "removed file", "(present)", None)
        self.compare_texts()
        for kind, before, after in picture_differences(old.pictures(game), new.pictures(game)):
            self.everywhere("interface", f"picture of {kind}", "picture", before, after)

    def everywhere(self, *difference):
        file, name, kind, old, new = difference
        self.found += [Difference(file, name, kind, start, old, new) for start in STARTS]

    # -- things that are the same in every start

    def compare_file(self, rel):
        is_new = rel not in self.old.files
        after = self.new.read(rel)
        if rel in self.scripts:
            before = self.old.read(rel) if not is_new else b""
            old_form = (before.startswith(BOM), *braces(decode(before)), is_utf8(before))
            new_form = (after.startswith(BOM), *braces(decode(after)), is_utf8(after))
            if (new_form[1:] != (0, 0, True)) if is_new else old_form != new_form:
                self.everywhere(rel, "(BOM, braces, UTF-8)", "form", str(old_form), str(new_form))
            if is_new and rel.startswith("history/countries/"):  # it may stand in for another file of the same country
                self.everywhere(rel, WHOLE, "new file", None, digest(after))
        elif is_text_file(rel):
            self.check_text_file(rel, b"" if is_new else self.old.read(rel), after)
        elif is_new or rel not in self.old.files:
            self.everywhere(rel, WHOLE, "new file" if is_new else "changed file", None, digest(after))
        else:
            before = self.old.read(rel)
            if before.replace(b"\r\n", b"\n") != after.replace(b"\r\n", b"\n"):
                self.everywhere(rel, WHOLE, "changed file", digest(before), digest(after))

    def check_text_file(self, rel, before, after):
        if not after.startswith(BOM):
            self.everywhere(rel, "(BOM)", "localisation", "yes", "no")
        if not is_utf8(after):
            self.everywhere(rel, "(UTF-8)", "localisation", "yes", "no")
        header = language(decode(after))
        if header is None or (rel in self.old.files and header != language(decode(before))):
            self.everywhere(rel, "(language line)", "localisation", language(decode(before)), header)
        elif not rel.endswith(f"_{header}.yml"):  # the game goes by the name
            self.everywhere(rel, "(file name)", "localisation", None, rel)

    @cached_property
    def text_rows(self) -> list[tuple]:
        known = self.new._text_rows
        if (self.old, self.game) not in known:
            known[self.old, self.game] = list(self.text_differences())
        return known[self.old, self.game]

    def compare_texts(self):
        of_new_names = defaultdict(list)
        for rel, name, old, new, key in self.text_rows:
            if key is None:
                self.everywhere(rel, name, "localisation", old, new)
            # A text only new scripts name waits like them until something that runs in an old start does.
            elif any(called(key, live) for live in self.live):
                of_new_names[rel].append(f"{name}: {new}")
        for rel, texts in of_new_names.items():
            self.everywhere(rel, "(texts of new names)", "localisation", None, "\n".join(sorted(texts)))

    def text_differences(self):
        """By what the player reads: file, name, old and new text, and the key if v6.4.0 did not use it yet.
        A text belongs to the file that held it in v6.4.0, or to its new one. A file of the mod takes the place of the
        game's file of the same path: runs of v6.4.0 showed the mod's names from such files."""
        files = [rel for rel in (*self.files.changed, *self.files.new, *self.files.removed) if is_text_file(rel)]
        of_game, game_index = (game_texts(self.game), game_text_index(self.game)) if self.game else ({}, {})
        slots = dict.fromkeys(slot for rel in files for texts in (
            self.old.texts_of(rel) if rel in self.old.files else (), self.new.texts_of(rel) if rel in self.new.files else (),
            of_game.get(rel.lower(), ())) for slot, _value in texts)
        covered = [{rel.lower() for rel in side.files if is_text_file(rel)} for side in (self.old, self.new)]
        for slot in slots:
            (spoken, key), own = slot, [side.texts.get(slot, []) for side in (self.old, self.new)]
            before, after = (texts + [w for w in game_index.get(slot, ()) if w[0] not in taken]
                             for texts, taken in zip(own, covered))
            old, new = shown_text(before), shown_text(after)
            if old == new:
                continue
            if own[1] and not own[0]:  # v6.4.0 left it to the game, or to nobody
                old = None
            homes = [w[0] for texts in own for w in sorted(texts, key=lambda w: "/replace/" not in w[0])]
            rel = homes[0] if homes else next(w[0] for w in (*before, *after))
            name = key if spoken == "l_" + rel.split("/")[1] else f"{key} ({spoken})"
            # The game itself asks for the name of every victory point, and shows none when there is no text.
            used = (before or key.startswith("VICTORY_POINTS_") or any(not value for _rel, value in own[1])
                    or any(self.used_before(n, rel) for n in loc_names(key)))
            yield rel, name, old, new, None if used else key

    def used_before(self, name, rel) -> bool:
        """v6.4.0, or a part of the game it does not replace, already uses this name."""
        if self.old.names.has(name):
            return True
        return bool(self.game) and rel.startswith(("localisation/", "interface/")) and vanilla_names(self.game).has(name)

    # -- scripts, once for each start

    def compare_scripts(self, start):
        dead: frozenset = frozenset()
        while True:
            differences, idle, live = self.script_pass(start, dead)
            now_dead = frozenset(f for f in self.new_flags if not live.has(f, anything))
            if now_dead <= dead:
                break
            dead |= now_dead
        self.found += differences
        self.inert[start] = idle
        self.live.append(live)

    @cached_property
    def new_flags(self) -> set[str]:
        """Flags that scripts now ask for and v6.4.0 has never heard of."""
        found = {unquote(v) for rel in self.scripts for v in flags_read(self.new.nodes(rel))}
        return {f for f in found if re.fullmatch(r"\w+", f) and not self.old.names.has(f)}

    def script_pass(self, start, dead):
        differences, of_places, waiting, live = [], [], [], Names()
        for rel in (*self.files.changed, *self.files.new):
            if rel.startswith(("map/", "common/", "music/", "sound/")) and rel not in self.scripts:
                live.add(self.new.read(rel))
        for rel in self.scripts:
            before = objects(rel, self.old.folded(rel, start, frozenset())) if rel in self.old.files else {}
            after = objects(rel, self.new.folded(rel, start, dead))
            fresh, moved = [], []
            kind = "interface" if rel.startswith("interface/") else "script"
            for name in (*before, *(n for n in after if n not in before)):
                if name not in before:
                    keys = names_if_inert(rel, name, after[name])
                    if keys and not any(self.used_before(k, rel) for k in keys):
                        waiting.append((Difference(rel, name, kind, start, None, after[name]), keys))
                        fresh.append(name)
                        continue
                was, now = before.get(name), after.get(name)
                if was is not None and now is not None and places(rel, was) != places(rel, now):
                    moved.append((name, places(rel, was), places(rel, now)))
                    now = was if same_content(was, now) else with_places(now, was[2])
                if was != now:
                    differences.append(Difference(rel, name, kind, start, was, now))
            if moved:
                live.add("\n".join(strings_written(tuple(m[2] for m in moved))).encode("utf-8"))
                of_places.append(Difference(rel, "(places)", kind, start, places_text(moved, 1), places_text(moved, 2)))
            old_order, new_order = [n for n in before if n in after], [n for n in after if n in before]
            if old_order != new_order:
                differences.append(Difference(rel, "(order)", kind, start, "\n".join(old_order), "\n".join(new_order)))
        # A new object that only acts when called stays out until something that does run names it, a text included.
        running, shown = differences, [new for *_row, new, key in self.text_rows if new and key is None]
        unseen = [(key, new) for *_row, new, key in self.text_rows if new and key is not None]
        while running or shown:
            for difference in running:
                live.add("\n".join(strings_written(difference.new)).encode("utf-8"))
            live.add("\n".join(call for text in shown for call in TEXT_CALLS.findall(text)).encode("utf-8"))
            running = [d for d, keys in waiting if any(live.has(k, anything) for k in keys)]
            waiting = [w for w in waiting if w[0] not in running]
            differences = differences + running
            seen = [(key, new) for key, new in unseen if called(key, live)]
            unseen, shown = [t for t in unseen if t not in seen], [new for _key, new in seen]
        return differences + of_places, len(waiting), live


def anything(_part: bytes) -> bool:
    return True


def called(key: str, live: Names) -> bool:
    """Whether one of these names calls the text."""
    return any(live.has(n, anything) for n in loc_names(key))


@lru_cache(maxsize=None)
def vanilla_names(game: Path) -> Names:
    found = Names()
    for folder in ("localisation/english", "localisation/simp_chinese", "interface"):
        for path in (game / folder).rglob("*"):
            if path.suffix in (".yml", ".gui", ".gfx"):
                found.add(path.read_bytes(), built=False)
    return found


def flags_read(nodes):
    for n in nodes:
        reads = FLAG_READ.fullmatch(key_of(n))
        if is_block(n):
            if reads:
                yield from (c.value for c in n.value if c.key == "flag" and isinstance(c.value, str))
            yield from flags_read(n.value)
        elif reads and n.value:
            yield n.value


def strings_written(node):
    """Every string of a folded piece except the flags it only asks for."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, tuple):
        if not (len(node) == 3 and isinstance(node[0], str) and FLAG_READ.fullmatch(node[0].lower())):
            for part in node:
                yield from strings_written(part)


# ------------------------------------------------------------------------------------------------ approvals

APPROVAL_FIELDS = {"file", "object", "starts", "old", "new", "reason", "decision"}


def summary(differences) -> list[dict]:
    """One row for each distinct difference, with the starts it shows up in."""
    rows: dict = {}
    for d in differences:
        slot = (d.file, d.object, d.kind, digest(d.old), digest(d.new))
        rows.setdefault(slot, []).append(d)
    return [{"file": f, "object": o, "kind": k, "starts": [d.start for d in ds], "old": a, "new": b,
             "diff": text_diff(ds[0].old, ds[0].new)} for (f, o, k, a, b), ds in rows.items()]


def load_approvals(path: Path) -> list[dict]:
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CannotRun(f"approvals {path}: {error}") from error
    if not isinstance(entries, list):
        raise CannotRun(f"approvals {path}: not a list")
    for entry in entries:
        missing = APPROVAL_FIELDS - {k for k, v in entry.items() if v}
        if missing:
            raise CannotRun(f"approval for {entry.get('file')} {entry.get('object')}: missing {', '.join(sorted(missing))}")
    return entries


def judge(rows: list[dict], approvals: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """Unapproved differences, approved ones, and approvals that fit nothing any more."""
    def slot(x):
        return x["file"], x["object"], tuple(sorted(x["starts"])), x["old"], x["new"]
    allowed, present = {slot(a) for a in approvals}, {slot(r) for r in rows}
    return ([r for r in rows if slot(r) not in allowed], [r for r in rows if slot(r) in allowed],
            [a for a in approvals if slot(a) not in present])


# ------------------------------------------------------------------------------------------------ rules

START_1938 = (1938, 9, 28)
START_TRIGGER = re.compile(r"DHGE_(start_\d{4}|s38_(plot|history)_line)")
WINDOW_1938 = ((1938, 9, 1, 0), (1939, 1, 1, 0))


def wrong_start_triggers(package: Package) -> list[str]:
    """Each old start must be recognised by its own trigger and by no other."""
    bad = []
    for start, day in STARTS.items():
        fold = Fold(day, package.defs)
        for name in filter(START_TRIGGER.fullmatch, package.defs.triggers):
            if fold.constant(name) is not (name == f"DHGE_start_{start}"):
                bad.append(f"{name} is {fold.constant(name)} in the {start} start")
    return bad


def calls_without_country(package: Package) -> list[str]:
    """Start triggers and scripted effects in the outermost on_startup scope: the game reports Invalid Scope and skips them."""
    guards, bad = package.start_triggers, []

    def walk(nodes, where, seen):
        for n in nodes:
            if n.key in guards or START_TRIGGER.fullmatch(n.key or ""):
                bad.append(f"{where}: {n.key} is called before a country is set")
            if n.key in package.defs.effects and n.key not in seen:
                bad.append(f"{where}: {n.key} is called before a country is set")
                for body in package.defs.effects[n.key]:
                    walk(body, f"{where} > {n.key}", seen | {n.key})
            if not is_block(n):
                continue
            if key_of(n) == "random_list":  # its numbers are weights, not states
                for entry in filter(is_block, n.value):
                    walk(entry.value, where, seen)
            elif not (SCOPE.fullmatch(n.key or "") or key_of(n).startswith(("every_", "random_", "any_", "all_"))):
                walk(n.value, where, seen)

    for rel in package.under("common/on_actions"):
        for top in package.nodes(rel):
            for hook in top.value if is_block(top) else ():
                if key_of(hook) == "on_startup" and is_block(hook):
                    walk(hook.value, rel, frozenset())
    return bad


def open_history_blocks(package: Package) -> list[str]:
    """A 1938 history block also runs in the 1946 and 1950 starts, so all of it must be guarded.

    The one exception is a state owner, which no guard can hold: the next dated block must give the state back.
    """
    bad = []

    def owners(nodes):
        return [n.value for n in nodes if key_of(n) == "owner"]

    def given_back(nodes):
        """The owner lines of 1938, when 1939.1.1 holds nothing but the owner the state had before."""
        after = [n.value for n in nodes if is_block(n) and as_date(n.key) == WINDOW_1938[1]]
        first = owners(nodes)
        return len(first) == 1 and len(after) == 1 and len(after[0]) == 1 and owners(after[0]) == first

    def dated(nodes):
        for n in nodes:
            if is_block(n):
                if WINDOW_1938[0] <= (as_date(n.key) or (0,)) < WINDOW_1938[1]:
                    yield n, given_back(nodes)
                yield from dated(n.value)

    for rel in package.holding(b"1938.", "history"):
        for n, returned in dated(package.nodes(rel)):
            for start in ("1946", "1950"):
                left = Fold(STARTS[start], package.defs).effects(n.value)
                if returned:
                    left = [x for x in left if x[0] != "owner"]
                if left or not n.value:
                    bad.append(f"{rel}: {n.key} also runs in {start}: {'; '.join(x.strip() for x in render(left)[:3])}")
    return bad


def inner_else(package: Package) -> list[str]:
    """An else inside its own if is left unfolded, so a new start guard must put it after the if."""
    guards, bad = package.start_triggers, []

    def walk(nodes, rel):
        for n in nodes:
            if is_block(n):
                limit = next((c for c in n.value if key_of(c) == "limit"), None)
                if key_of(n) in ("if", "else_if") and limit and has_loose_else(n.value) and guards & set(strings(limit)):
                    bad.append(f"{rel}: else inside an if that asks for the start; write it after the if")
                walk(n.value, rel)

    for rel in {r for word in (b"DHGE_start_", b"DHGE_s38_") for r in package.holding(word, "common", "events", "history")}:
        walk(package.nodes(rel), rel)
    return bad


def reads(*folders: str):
    """For a rule that reads the whole map: packages with the same files in these folders share its result."""
    def wrap(rule):
        def shared(package: Package) -> list[str]:
            if shared not in package._rules:
                package._rules[shared] = rule(package)
            return package._rules[shared]
        shared.folders = tuple(f"{folder}/" for folder in folders)
        return shared
    return wrap


# -- who owns what on the first day

TAG_WORD = re.compile(r"(?!NOT|AND)[A-Z][A-Z0-9]{2}")


def pieces(folded) -> tuple:
    """The parts of a folded block; a condition that was reduced to one part comes without its list."""
    if isinstance(folded, bool) or not folded:
        return ()
    single = len(folded) == 3 and (folded[0] is None or isinstance(folded[0], str))
    return (folded,) if single else tuple(folded)


def met(test, owners: dict[int, str], state=None, country="") -> bool | None:
    """A folded condition, when who owns which state decides it; None when something else does."""
    if isinstance(test, bool):
        return test
    results = []
    for key, _op, value in pieces(test):
        word, result = (key or "").lower(), None
        if word in ("and", "or", "not"):
            inner = [met((p,), owners, state, country) for p in pieces(value)]
            if word == "and":
                result = False if False in inner else None if None in inner else True
            else:
                result = True if True in inner else None if None in inner else False
                result = (None if result is None else not result) if word == "not" else result
        elif (key or "").isdigit():
            result = value if isinstance(value, bool) else met(value, owners, int(key), country)
        elif TAG_WORD.fullmatch(key or ""):
            result = value if isinstance(value, bool) else met(value, owners, state, key)
        elif word == "is_owned_by" and state in owners:
            result = owners[state] == value if TAG_WORD.fullmatch(value or "") else None
        elif word == "owns_state" and country and str(value).isdigit():
            result = owners.get(int(value)) == country
        results.append(result)
    return False if False in results else None if None in results else True


def running(nodes, owners, state=None, country=""):
    """(country, state, key, value) of every folded effect that can run, in order.

    Conditions on owners are worked out, any other counts as met.
    """
    for key, _op, value in nodes:
        if key == "if_chain":
            for _word, _is, (test, body) in value:
                result = met(test, owners, state, country)
                if result is not False:
                    yield from running(body, owners, state, country)
                if result is True:
                    break
            continue
        word = (key or "").lower()
        if word in CONDITIONS:
            continue
        yield country, state, key, value
        if isinstance(value, tuple):
            inner_state = int(key) if (key or "").isdigit() else state
            yield from running(value, owners, inner_state, key if TAG_WORD.fullmatch(key or "") else country)


def moves(nodes, owners: dict[int, str]):
    """(state, new owner) for every handover in folded effects."""
    for country, state, key, value in running(nodes, owners):
        word = (key or "").lower()
        if word == "transfer_state" and country:
            sid = int(value) if str(value).isdigit() else state if value == "PREV" else None
            if sid is not None:
                yield sid, country
        elif word in ("transfer_state_to", "set_state_owner_to") and state is not None and isinstance(value, str):
            yield state, value
        elif word == "annex_country" and country:
            gone = value if isinstance(value, str) else field((key, "=", value), "target")
            yield from ((sid, country) for sid, owner in owners.items() if owner == gone)
        elif word.startswith("every_") and isinstance(value, tuple) and isinstance(new := field((key, "=", value), "transfer_state_to"), str):
            limit = next((c[2] for c in value if c[0] == "limit"), ())
            listed = [v for part in pieces(limit) for k, _is, v in ((part, *pieces(part[2])) if isinstance(part[2], tuple) else (part,)) if k == "state"]
            yield from ((int(sid), new) for sid in listed if str(sid).isdigit())


class StartMap(NamedTuple):
    first: dict[int, str]    # owner without any dated block
    owners: dict[int, str]   # owner when the start begins
    held: dict[int, tuple[int, str]]  # province -> state, holder, where the history sets one
    crashes: list[str]


class StateHistory(NamedTuple):
    rel: str
    sid: int
    nodes: tuple


def state_histories(package: Package) -> list[StateHistory]:
    """By number, the order in which the engine runs them. Empty for a package that holds only some of the states."""
    found = []
    for rel in package.under("history/states"):
        for body in (n.value for n in package.nodes(rel) if n.key == "state" and is_block(n)):
            sid = next((c.value for c in body if c.key == "id" and not is_block(c)), None)
            if sid and sid.isdigit():
                found.append(StateHistory(rel, int(sid), tuple(n for c in body if c.key == "history" and is_block(c) for n in c.value)))
    found.sort(key=lambda s: s.sid)
    return found if [s.sid for s in found] == list(range(1, len(found) + 1)) else []


def start_map(package: Package, states: list[StateHistory], day) -> StartMap:
    fold = Fold(day, package.defs)
    first = {s.sid: next((unquote(n.value) for n in s.nodes if key_of(n) == "owner"), "") for s in states}
    owners, left, held, crashes = dict(first), Counter(first.values()), {}, []

    def give(sid, new, by_effect, rel):
        old = owners[sid]
        if new == old:
            return
        if by_effect and left[old] == 1:
            crashes.append(f"{rel}: an effect takes the last state of {old} in the {day[0]} start; the game crashes")
        left[old] -= 1
        left[new] += 1
        owners[sid] = new

    for s in states:
        for block in fold.effects(tuple(n for n in s.nodes if as_date(n.key)), dated=True):
            for node in block[2]:
                if node[0] == "owner":
                    give(s.sid, node[2], False, s.rel)
                    continue
                for sid, new in moves(((str(s.sid), "=", (node,)),), owners):
                    if sid in owners:
                        give(sid, new, True, s.rel)
                for country, _state, key, value in running((node,), owners, s.sid):
                    if key == "set_province_controller" and country and str(value).isdigit():
                        held[int(value)] = s.sid, country
    return StartMap(first, owners, held, crashes)


@reads("history/states")
def ownership_problems(package: Package) -> list[str]:
    """No start may crash on a handover, and 1938 may only use a bare owner line where an effect would crash."""
    states = state_histories(package)
    bad = [line for day in (*STARTS.values(), START_1938) for line in start_map(package, states, day).crashes]
    if not states:
        return bad
    left = Counter(start_map(package, states, STARTS["1933"]).owners.values())
    owners = start_map(package, states, START_1938).owners
    for s in states:
        old, new = next((n.value for n in s.nodes if key_of(n) == "owner"), ""), owners[s.sid]
        bare = [n for n in s.nodes if is_block(n) and WINDOW_1938[0] <= (as_date(n.key) or (0,)) < WINDOW_1938[1]
                and any(key_of(c) == "owner" for c in n.value)]
        if bare and left[old] > 1:
            bad.append(f"{s.rel}: a bare owner line in 1938, but {old} has {left[old] - 1} more states; use transfer_state in the guard")
        left[old] -= 1
        left[new] += 1
    return bad


def owner_differences(old: Package, new: Package) -> list[str]:
    """The old starts must still begin with every state in the same hands as in v6.4.0."""
    states = [state_histories(p) for p in (old, new)]
    bad = []
    for start, day in STARTS.items():
        before, after = (start_map(p, s, day).owners for p, s in zip((old, new), states))
        bad += [f"state {sid} belongs to {after.get(sid)} instead of {before.get(sid)} in the {start} start"
                for sid in sorted(before.keys() | after.keys()) if before.get(sid) != after.get(sid)]
    return bad


@reads("history/states", "common/on_actions")
def startup_conflicts(package: Package) -> list[str]:
    """Startup scripts that take away a state whose owner the 1938 history has just changed."""
    states = state_histories(package)
    if not states:
        return []
    played = start_map(package, states, START_1938)
    changed = {sid for sid, owner in played.owners.items() if owner != played.first[sid]}
    fold, bad = Fold(START_1938, package.defs), []

    def expanded(nodes, seen):
        """Folded effects with the scripted effects they call written out."""
        for key, op, value in nodes:
            if key == "if_chain":
                yield key, op, tuple((word, is_, (test, tuple(expanded(body, seen)))) for word, is_, (test, body) in value)
            elif value == "yes" and key in package.defs.effects and key not in seen:
                for body in package.defs.effects[key]:
                    yield from expanded(fold.scoped(fold.effects, body), seen | {key})
            elif isinstance(value, tuple) and (key or "").lower() not in CONDITIONS:
                yield key, op, tuple(expanded(value, seen)) if all(isinstance(v, tuple) for v in value) else value
            else:
                yield key, op, value

    for rel in package.under("common/on_actions"):
        for top in fold.file(rel, package.nodes(rel)):
            for hook in top[2] if isinstance(top[2], tuple) else ():
                if (hook[0] or "").lower() != "on_startup" or not isinstance(hook[2], tuple):
                    continue
                for sid, new in moves(tuple(expanded(hook[2], frozenset())), played.owners):
                    if sid in changed and new != played.owners[sid]:
                        bad.append(f"{rel}: on_startup gives state {sid} to {new}; the 1938 history gives it to {played.owners[sid]}")
    return list(dict.fromkeys(bad))


# -- who is at war with whom in 1938

@reads("history", "common/country_tags")
def war_problems(package: Package) -> list[str]:
    """Wars, subjects and alliances of the 1938 history name countries that exist, and occupied ground has a war behind it."""
    states = state_histories(package)
    if not states:
        return []
    played = start_map(package, states, START_1938)
    alive, fold, bad = set(played.owners.values()), Fold(START_1938, package.defs), []
    order = [n.key for rel in sorted(package.under("common/country_tags")) for n in package.nodes(rel) if n.key]
    files = {Path(rel).name[:3]: rel for rel in package.under("history/countries")}
    wars: dict[frozenset, str] = {}

    def text(value, name):
        return value if isinstance(value, str) else field(("", "=", value), name) or ""

    for tag in dict.fromkeys((*(tag for tag in order if tag in files), *sorted(files))):
        rel = files[tag]
        for country, _state, key, value in running(fold.file(rel, package.nodes(rel)), played.owners, None, tag):
            if key in ("declare_war_on", "add_to_war"):
                enemy = text(value, "target" if key == "declare_war_on" else "enemy")
                needed = [country, enemy, *([text(value, "targeted_alliance")] if key == "add_to_war" else [])]
                wars[frozenset((country, enemy))] = rel
            elif key in ("set_autonomy", "puppet"):
                subject = text(value, "target")
                needed = [subject]
                at_war = next((pair for pair in wars if pair & {country, subject}), None)
                if at_war and (key == "puppet" or text(value, "end_wars") != "no"):
                    bad.append(f"{rel}: {key} for {subject} after the war of {' and '.join(sorted(at_war))} ends that war;"
                               " write it before the war or add end_wars = no")
            elif key == "add_to_faction":
                needed = [value]
            else:
                continue
            bad += [f"{rel}: {key} names {name}, which has no state in 1938" for name in needed if name not in alive]
    for prov, (sid, holder) in sorted(played.held.items()):
        owner = played.owners[sid]
        if holder != owner and frozenset((holder, owner)) not in wars:
            bad.append(f"state {sid}: {holder} holds province {prov} of {owner} without a war between them")
    return bad


def check_rules(package: Package) -> list[str]:
    return (wrong_start_triggers(package) + calls_without_country(package) + open_history_blocks(package) + inner_else(package)
            + ownership_problems(package) + startup_conflicts(package) + war_problems(package))


# ------------------------------------------------------------------------------------------------ command line

def git(*args: str) -> bytes:
    run = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True)
    if run.returncode or not run.stdout:
        raise CannotRun(f"git {' '.join(args)}: {run.stderr.decode(errors='replace').strip()}")
    return run.stdout


def released_files() -> dict[str, str]:
    """mod/ of the release: path below mod/ -> git blob hash."""
    rows = (row.split("\t", 1) for row in git("ls-tree", "-r", "-z", TAG, "mod/").decode("utf-8").split("\0") if row)
    return {path.removeprefix("mod/"): head.split()[2] for head, path in rows}


class Build(NamedTuple):
    """What a release takes from outside mod/."""
    replace_paths: set[str]    # folders of the game that are not loaded
    layer: dict[str, str]      # files of the Darkest Hour base: path -> SHA-256
    stubs: set[str]            # files of the game that are blanked

    @classmethod
    def read(cls, source) -> Build:
        """source: path in the repository -> bytes."""
        try:
            return cls(set(json.loads(source(TEMPLATE))["replace_paths"]),
                       {rel: entry["sha256"] for rel, entry in json.loads(source(LAYER))["files"].items()},
                       set(json.loads(source(STUBS))["stubs"]))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise CannotRun(f"build inputs: {type(error).__name__} {error}") from error


def build_differences(old: Build, new: Build, overlay: Path) -> list[Difference]:
    """overlay: mod/, whose files go over the base layer and the stubs."""
    rows = [(TEMPLATE, f"replace_path {p}", p if p in old.replace_paths else None, p if p in new.replace_paths else None)
            for p in sorted(old.replace_paths ^ new.replace_paths)]
    for rel in sorted(old.layer.keys() | new.layer.keys()):
        before, after = old.layer.get(rel), new.layer.get(rel)
        if before != after and not (after is None and (overlay / rel).is_file()):
            rows.append((LAYER, rel, before, after))
    rows += [(STUBS, rel, "blank" if rel in old.stubs else None, "blank" if rel in new.stubs else None)
             for rel in sorted(old.stubs ^ new.stubs) if not (overlay / rel).is_file()]
    return [Difference(file, name, "build", start, before, after) for file, name, before, after in rows for start in STARTS]


def load(old_dir: Path, new_dir: Path) -> tuple[Package, Package]:
    for folder in (old_dir, new_dir):
        if not folder.is_dir():
            raise CannotRun(f"{folder} does not exist")
    for name in FOLDERS:
        if not (old_dir / name).is_dir():
            raise CannotRun(f"{old_dir} is not a complete package: no {name}/")
    return Package.of(old_dir), Package.of(old_dir, new_dir)


def check_baseline(old: Package, released: dict[str, str], build: Build) -> None:
    """The frozen copy must be the release's text, complete and unchanged, or every comparison with it is worthless."""
    def intact(rel):
        if rel in released:
            return is_released(old.read(rel), released[rel])
        if rel in build.layer:
            return sha256(old.read(rel)) == build.layer[rel]
        return rel in build.stubs and not old.read(rel)

    wanted = {*released, *build.layer, *build.stubs}
    missing = [rel for rel in wanted if in_folders(rel) and Path(rel).suffix not in NOT_FROZEN and rel not in old.files]
    wrong = [rel for rel in old.files if in_folders(rel) and not intact(rel)]
    for what, found in (("lacks", missing), ("differs in", wrong)):
        if found:
            raise CannotRun(f"the baseline is not {TAG}: it {what} {len(found)} files, first {min(found)}")


def compare_command(args) -> int:
    approvals = load_approvals(args.approved)
    old, new = load(args.old, args.new)
    if not (args.game / "localisation").is_dir():
        raise CannotRun(f"game folder {args.game} not found (set HOI4_GAME_DIR)")
    released, before = released_files(), Build.read(lambda path: git("show", f"{TAG}:{path}"))
    now = Build.read(lambda path: (ROOT / path).read_bytes())
    check_baseline(old, released, before)
    # A released file that is gone from mod/ is still supplied by the frozen copy, so take it out here.
    new = new.but({rel: None for rel in released if rel in new.files and not (args.new / rel).is_file()})
    result = Comparison(old, new, released, args.game, now.replace_paths, before.layer)
    open_rows, approved, stale = judge(summary(result.found + build_differences(before, now, args.new)), approvals)
    broken = check_rules(new) + owner_differences(old, new)
    files = result.files
    print(f"files: {len(files.changed)} changed, {len(files.new)} new, {len(files.removed)} removed"
          f" ({len(files.pictures)} new pictures or sounds, checked only for what they replace)")
    for word, names in (("new", files.new), ("removed", files.removed)):
        for rel in names:
            print(f"  {word}: {rel}")
    print("new objects nothing in the start calls: " + ", ".join(f"{s}: {n}" for s, n in result.inert.items()))
    print(f"\nAPPROVED DIFFERENCES: {len(approved)}")
    decided = {(a["file"], a["object"], *sorted(a["starts"])): a["decision"] for a in approvals}
    for row in approved:
        slot = row["file"], row["object"], *sorted(row["starts"])
        print(f"  {row['file']} | {row['object']} | {'/'.join(row['starts'])} | {decided[slot]}")
    print(f"\nUNAPPROVED DIFFERENCES: {len(open_rows)}")
    for row in open_rows:
        print(f"  {row['file']} | {row['object']} | {row['kind']} | {'/'.join(row['starts'])}")
        print("\n".join("      " + line for line in row["diff"][:args.lines]))
        if len(row["diff"]) > args.lines:
            print(f"      ... {len(row['diff']) - args.lines} more lines (all of them with --json or a larger --lines)")
    for entry in stale:
        print(f"\nAPPROVAL FITS NOTHING: {entry['file']} | {entry['object']} | {'/'.join(entry['starts'])}")
    for line in broken:
        print(f"\nRULE: {line}")
    clean = not (open_rows or stale or broken)
    if args.json:
        args.json.write_text(json.dumps({"clean": clean, "files": files._asdict(), "unapproved": open_rows,
                                         "approved": approved, "stale_approvals": stale, "rules": broken},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{'CLEAN' if clean else 'NOT CLEAN'}: {len(open_rows)} unapproved differences, {len(stale)} stale approvals,"
          f" {len(broken)} broken rules")
    return 0 if clean else 1


def explain_command(args) -> int:
    """What one file means in one start. Flags that v6.4.0 did not have are left as written here."""
    old, new = load(args.old, args.new)
    rel = args.file.replace("\\", "/").removeprefix("mod/")
    if rel not in new.files and rel not in old.files:
        raise CannotRun(f"{rel} is in neither tree")
    sides = [objects(rel, p.folded(rel, args.start, frozenset())) if rel in p.files else {} for p in (old, new)]
    moved = [(n, *(places(rel, side[n]) for side in sides)) for n in sides[0] if n in sides[1]]
    if args.object == "(places)" and (moved := [m for m in moved if m[1] != m[2]]):
        print("\n".join(text_diff(places_text(moved, 1), places_text(moved, 2))))
        return 0
    names = [n for n in dict.fromkeys((*sides[0], *sides[1])) if args.object in n]
    if not names:
        raise CannotRun(f"no object {args.object!r} in {rel}")
    for name in names:
        before, after = sides[0].get(name), sides[1].get(name)
        print(f"== {name} | {args.start} | {'same' if before == after else 'DIFFERENT'}")
        if before != after:
            print("\n".join(text_diff(before, after)))
        elif args.object:
            print("\n".join(render(after)))
    return 0


def rules_command(args) -> int:
    old, new = load(args.old, args.new)
    broken = check_rules(new) + owner_differences(old, new)
    print("\n".join(broken) or "all rules kept")
    return 1 if broken else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, run in (("compare", compare_command), ("explain", explain_command), ("rules", rules_command)):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        sub.add_argument("--old", type=Path, default=OLD, help="complete v6.4.0 package")
        sub.add_argument("--new", type=Path, default=NEW, help="mod folder, laid over the package")
        if name == "compare":
            sub.add_argument("--json", type=Path)
            sub.add_argument("--approved", type=Path, default=APPROVED)
            sub.add_argument("--game", type=Path, default=DEFAULT_GAME_DIR)
            sub.add_argument("--lines", type=int, default=40, help="diff lines shown for each difference")
        if name == "explain":
            sub.add_argument("file")
            sub.add_argument("object", nargs="?", default="")
            sub.add_argument("--start", choices=STARTS, required=True)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (CannotRun, OSError) as error:
        print(f"CANNOT RUN: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
