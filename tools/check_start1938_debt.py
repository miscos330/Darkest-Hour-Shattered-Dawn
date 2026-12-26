#!/usr/bin/env python3
"""Fail when an old script can still change the German debt number on the plot line of the 1938 start.

On that line the player has to bring the debt from 72 to below 66 in 85 days, so one forgotten 20-point button would
solve the whole problem. The check works out what is still open there: start date, the window of dates, the flags the
start sets and the trees Germany can have are taken as known; every other condition counts as "may be met". From the
hooks, decisions, missions, focuses, windows and self-firing events that stay open it follows every event and scripted
effect they name, and every closed decision, mission and focus they start or complete by effect. A script that is reached
and writes DHGE_ger_mefo_debt or DHGE_mefo_debt, gives Germany one of the old trees, sets a flag the check takes for
absent or clears one it takes for set must be listed in WHITELIST with a reason. An entry that is no longer reached, or
writes more or less often than listed, fails too. New content has to use DHGE_s38_debt_effect with one of the REASONS
or TABLE_REASONS; a number of TABLE_BLOCKS that is not listed yet passes for the files of the 1938 start as long as it
stands for one change of at most 8 points, and is named in the output.
Whoever opens the old debt system again with DHGE_s38_debt_return_effect must be listed in RETURN_CALLERS.

    python -X utf8 tools/check_start1938_debt.py          # exit 0 clean, 1 a writer is open, 2 the check could not run
    python -X utf8 tools/check_start1938_debt.py --list   # also show the way to every writer that was found

Not covered: scripts of the base package that mod/ does not replace, names a script puts together at run time, what
the old debt system does after a listed caller has opened it again, and the tree that takes over after the handover.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict, deque
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.dhge_start_gate import CannotRun, Fold, Package, as_date, is_block, key_of, objects, raw, unquote  # noqa: E402

MOD = ROOT / "mod"
START = (1938, 9, 28)
# The debt puzzle runs for 85 days and the tree changes on day 90. The old system stays closed until chapter two is
# written, so the check looks a little further than that.
WINDOW = ((1938, 9, 28, 0), (1939, 6, 30, 0))
PLOT_TREES = {"DHGE_GER_sep38"}
OLD_TREE = re.compile(r"(DHGE_GER_|GER_|DHGE_trackc_)\w+")
DEBT = {name.lower(): name for name in ("DHGE_ger_mefo_debt", "DHGE_mefo_debt")}

INIT, WRITER, RETURN = "DHGE_s38_debt_init_effect", "DHGE_s38_debt_effect", "DHGE_s38_debt_return_effect"
INIT_CALLER = "common/on_actions/DHGE_v20_on_actions.txt"
CHANGE, REASON = "DHGE_s38_debt_change", "DHGE_s38_debt_reason"

FLAGS = {
    "DHGE_scn_1938": True, "DHGE_s38_call_missed": True, "DHGE_s38_call_arrived": False,
    # DHGE_s38_coup_succeeded is left out on purpose: it is absent for the first twenty hours and set after that, so
    # what depends on it counts as "may be met". After an abort the old debt system is meant to be open.
    "DHGE_s38_plot_aborted": False,
    "DHGE_act2_active": False, "DHGE_act2_jumpstart": False, "DHGE_act2_yalta_active": False,
    "DHGE_act2_gcw_active": False, "DHGE_act2_ger_2a_loaded": False, "DHGE_v630_1950_bookmark_active": False,
}

# (object, what it changes) -> (number of writes, why it may).
WHITELIST: dict[tuple[str, str], tuple[int, str]] = {
    ("DHGE_v3_core_on_actions.txt:on_monthly", "DHGE_ger_mefo_debt"): (2, "+1 for every month of peace and its clamp"),
    (INIT, "DHGE_ger_mefo_debt"): (1, "the start value, 72"),
    (INIT, "DHGE_mefo_debt"): (1, "the start value, 0"),
    ("DHGE_v610_ensure_1933_minor_trees_effect", "GER_fascist"): (
        1, "day one: the tree of the history line, before the first night decides"),
    ("DHGE_v470_econ.1", "DHGE_mefo_debt"): (1, "multiplies the 0"),
    ("DHGE_s38_abort_effect", "DHGE_s38_plot_aborted"): (1, "the Gestapo came first; the puzzle is over"),
    (RETURN, "DHGE_v470_mefo_resolved"): (1, "only listed callers open the old system, see RETURN_CALLERS"),
    (RETURN, "DHGE_ger_fc_crunch_fired"): (1, "only listed callers open the old system, see RETURN_CALLERS"),
    ("DHGE_bop_GER_dec_audit_cabinet", "DHGE_ger_mefo_debt"): (
        2, "its panel opens with the next tree, and after a coup it leaves the debt alone"),
    ("DHGE_OBG_fan_berlin_crash_panic", "DHGE_ger_mefo_debt"): (2, "a tree that only the 1950 start gives to Burgundy"),
    ("DHGE_dmz_engine_on_actions.txt:on_war_relation_added", "DHGE_shanghai_isolated_island_active"): (
        1, "the settlements in Shanghai lose their peace when Japan fights Britain or America; no debt script reads it"),
    ("DHGE_dmz_engine_on_actions.txt:on_state_control_changed", "DHGE_shanghai_isolated_island_active"): (
        1, "China takes Shanghai back; no debt script reads it"),
}

# The handover ends the puzzle: from there on Germany has one of the old trees. Asked for once the effect exists.
HANDOVER: dict[tuple[str, str], tuple[int, str]] = {
    ("DHGE_s38_handover_military_effect", "DHGE_GER_military_empire"): (1, "day 90 or 150: the army takes over"),
    ("DHGE_s38_handover_republic_effect", "DHGE_GER_weimar_republic"): (1, "day 90 or 150: the republic takes over"),
}

# Object that calls DHGE_s38_debt_return_effect, as "file:name" -> why it may.
RETURN_CALLERS: dict[str, str] = {
    "common/scripted_effects/DHGE_s38_state_effects.txt:DHGE_s38_abort_effect":
        "the plot was called off, or a player chose the history line: Hitler, the old tree and the old debt system stay",
}

# Number for DHGE_s38_debt_reason -> (what it stands for, changes the design book allows).
REASONS: dict[int, tuple[str, tuple[int, ...]]] = {
    1: ("focus 25, the third production line stops", (-6,)),
    2: ("event .54, London extends the credit", (-8,)),
    3: ("event .49a, production is cut", (-5,)),
    4: ("focus 18b, Schacht's cabinet", (-4,)),
    5: ("focus 28, the Four Year Plan", (-4,)),
    6: ("the Condor Legion comes home", (-1,)),
    7: ("event .73a", (-3,)),
    8: ("event .73b", (-5,)),
    9: ("one more month of tightening", (-3,)),
    10: ("focus 6a, the army stays where it is, every month", (1,)),
    11: ("event .23b, the army waits in place", (1,)),
    12: ("event .34b, refugees are housed", (2,)),
    13: ("a shop is given back", (1,)),
    14: ("orders buy a command's obedience", (2,)),
    15: ("focus 15, the repeal", (2,)),
    16: ("event .85a, the emigration office is sealed", (1,)),
    17: ("event .49c, orders resume", (6,)),
    18: ("event .97b, the treasury pays for coal", (2,)),
    19: ("event .99a, the General Staff gets its money", (3,)),
    20: ("event .88b, refugees come first", (1,)),
    21: ("war with Czechoslovakia, every month", (2,)),
}

# Days 9 to 150, the table: numbers the book does not have.
TABLE_REASONS: dict[int, tuple[str, tuple[int, ...]]] = {
    30: ("event .54, London after a refusal extends half the credit", (-4,)),
    31: ("event .83b, looted owners are compensated", (1,)),
}
TABLE_BLOCKS = {  # who writes the content -> the numbers for reasons of his own
    "table": range(22, 25), "autumn": range(25, 30), "winter": range(30, 35), "crisis": range(35, 40),
    "Sudeten": range(40, 45), "focuses": range(45, 55), "decisions": range(55, 60), "handover": range(60, 65),
}
TABLE_FILE = re.compile(r"(common/\w+|events)/DHGE_(GER_)?s(38|ep38)_\w+\.txt")
TABLE_LIMIT = 8  # the biggest single change the book gives, London's credit

EVENT = re.compile(r"(country|news|state|unit_leader|operative_leader)_event")
GATES = ("allowed", "visible", "available", "activation", "allow_branch", "trigger", "available_if_capitulated")
WRITES = re.compile(r"(?!check_|has_|\w*temp_)\w+_variable|set_variable_to_random")
FLAG_WRITE = re.compile(r"(set|clr|modify)_(country|global)_flag")
# Effects that start or complete something whatever its own conditions say -> what they start, the key that names it.
STARTERS = {
    "activate_mission": ("closed decision", "mission"),
    "activate_decision": ("closed decision", "decision"),
    "activate_targeted_decision": ("closed decision", "decision"),
    "complete_national_focus": ("closed focus", "focus"),
}


class Plot(Fold):
    """The gate's folding, with what is known on the plot line."""

    def leaf(self, n):
        if n.key == "has_focus_tree" and unquote(n.value) not in PLOT_TREES and OLD_TREE.fullmatch(unquote(n.value) or ""):
            return False
        day = as_date(unquote(n.value)) if key_of(n) == "date" and isinstance(n.value, str) else None
        if day and n.op in ("<", ">"):
            first, last = WINDOW
            if n.op == ">":
                return True if first > day else None if last > day else False
            return True if last < day else None if first < day else False
        return super().leaf(n)

    def condition(self, n):
        if not is_block(n):
            known = self.leaf(n)
            return raw(n) if known is None else known
        if n.key == "check_variable" and len(n.value) == 1:
            var, op, value = n.value[0]
            if var == "DHGE_mefo_debt" and op in ("<", ">") and re.fullmatch(r"\d+(\.\d+)?", str(value)):
                return 0 < float(value) if op == "<" else False
        return super().condition(n)


Key = tuple[str, str]  # kind and name: a decision, a focus and a scripted effect may share a name


class Hit(NamedTuple):
    name: str           # the object that writes
    file: str
    what: str           # the variable, tree or flag
    times: int
    way: tuple[str, ...]


def walk(tree):
    """Every (key, operator, value) below."""
    todo = [tree]
    while todo:
        node = todo.pop()
        if len(node) == 3 and (node[0] is None or isinstance(node[0], str)):
            yield node
        todo += [part for part in node if isinstance(part, tuple)]


def value(body, key):
    return next((v for k, _o, v in body if k == key), None)


def named(inner, key):
    """The name in `effect = name` or `effect = { key = name }`."""
    return inner if isinstance(inner, str) else value(inner, key)


def closed(body, mission=False) -> bool:
    # On a mission, available is the goal and says nothing about whether it starts.
    return any(k in GATES and v is False and not (mission and k == "available") for k, _o, v in body)


def var_name(word) -> str:
    return word.rpartition(".")[2].split("^")[0].split("@")[0] if isinstance(word, str) else ""


def changes(body, flags: dict[str, bool]) -> Counter[str]:
    """How often a block writes a debt variable, gives an old German tree or changes a flag whose state is taken as known.

    A plain read, or the number as the source of another change, does not count.
    """
    out: Counter[str] = Counter()
    for key, _op, inner in walk(body):
        if not key or not inner:
            continue
        key = key.lower()
        if key == "load_focus_tree":
            tree = named(inner, "tree")
            if tree not in PLOT_TREES and OLD_TREE.fullmatch(tree or ""):
                out[tree] += 1
        elif FLAG_WRITE.fullmatch(key):
            flag = named(inner, "flag")
            if flags.get(flag) is (not key.startswith("set_")):
                out[flag] += 1
        elif WRITES.fullmatch(key):
            if isinstance(inner, str):
                names = {inner}
            else:
                # Joined conditions leave a block with one entry as that entry.
                entries = (inner,) if isinstance(inner[0], str) else inner
                pairs = {unquote(k).lower(): v for k, _o, v in entries if isinstance(k, str)}
                names = {pairs["var"]} if "var" in pairs else set(pairs)
            out.update(DEBT[name] for name in {var_name(name).lower() for name in names} & DEBT.keys())
    return out


def words(tree) -> set[str]:
    todo, out = [tree], set()
    while todo:
        for part in todo.pop():
            if isinstance(part, tuple):
                todo.append(part)
            else:
                out.add(part)
    return out


def with_children(names: Iterable[str], after: dict[str, set[str]]) -> set[str]:
    """Shared focuses a tree names, with everything that hangs below them."""
    todo, out = list(names), set()
    while todo:
        name = todo.pop()
        if name not in out:
            out.add(name)
            todo += after.get(name, ())
    return out


class World:
    """Everything the plot line can still run. folded: files already worked out for a package that differs elsewhere."""

    def __init__(self, package: Package, folded: dict[str, tuple] | None = None):
        self.package = package
        self.folded = dict(folded or {})
        self.fold = Plot(START, package.defs, preset_flags(package) | FLAGS)
        self.things: dict[Key, list[tuple[str, tuple]]] = defaultdict(list)  # file and body of every copy
        self.roots: dict[Key, None] = {}  # what the engine or the player can start
        self.read()

    def file(self, rel):
        if rel not in self.folded:
            self.folded[rel] = self.fold.file(rel, self.package.nodes(rel))
        return self.folded[rel]

    def add(self, kind: str, name: str, rel: str, body: tuple, root=True) -> None:
        self.things[kind, name].append((rel, body))
        if root:
            self.roots[kind, name] = None

    def read(self) -> None:
        files = self.package.under("common", "events")
        shut, windows = set(), {}
        for rel in (r for r in files if r.startswith("common/decisions/categories/")):
            for name, _op, body in self.file(rel):
                if isinstance(body, tuple):
                    if closed(body):
                        shut.add(name)
                    if value(body, "scripted_gui"):
                        windows.setdefault(value(body, "scripted_gui"), set()).add(name)
        for rel in files:
            if rel.startswith(("common/scripted_triggers/", "common/decisions/categories/")):
                continue
            nodes = [n for n in self.file(rel) if isinstance(n[2], tuple)]
            if rel.startswith("events/"):
                for key, _op, body in nodes:
                    if EVENT.fullmatch(key) and value(body, "id") and not closed(body):
                        self.add("event", value(body, "id"), rel, body, value(body, "is_triggered_only") != "yes")
            elif rel.startswith("common/scripted_effects/"):
                for key, _op, body in nodes:
                    self.add("effect", key, rel, body, root=False)
            elif rel.startswith("common/decisions/"):
                for category, _op, body in nodes:
                    for name, _o, inner in body:
                        if isinstance(inner, tuple):
                            is_open = category not in shut and not closed(inner, bool(value(inner, "days_mission_timeout")))
                            self.add("decision" if is_open else "closed decision", name, rel, inner, is_open)
            elif rel.startswith("common/national_focus/"):
                continue
            elif rel.startswith("common/scripted_guis/"):
                for _key, _op, body in nodes:
                    for name, _o, inner in body:
                        used = windows.get(name)
                        if isinstance(inner, tuple) and not closed(inner) and not (used and used <= shut):
                            self.add("window", name, rel, inner)
            elif rel.startswith("common/on_actions/"):
                for _key, _op, body in nodes:
                    for hook, _o, inner in body:
                        if isinstance(inner, tuple):
                            self.add("hook", f"{rel.rpartition('/')[2]}:{hook}", rel, inner)
            else:
                for key, _op, body in nodes:
                    self.add("script", f"{rel}:{key}", rel, body)
        self.focuses([rel for rel in files if rel.startswith("common/national_focus/")])

    def focuses(self, files) -> None:
        shared, after = [], defaultdict(set)
        mounted: dict[bool, set[str]] = {True: set(), False: set()}  # by an old German tree, by any other
        for rel in files:
            for key, _op, body in self.file(rel):
                if not isinstance(body, tuple):
                    continue
                if key == "focus_tree":
                    tree = value(body, "id")
                    old = tree not in PLOT_TREES and bool(OLD_TREE.fullmatch(tree or ""))
                    mounted[old] |= {v for k, _o, v in body if k in ("shared_focus", "joint_focus")}
                    for k, _o, focus in body:
                        if k == "focus" and isinstance(focus, tuple):
                            self.focus(rel, focus, not old)
                elif key in ("shared_focus", "joint_focus"):
                    shared.append((rel, body))
                    for k, _o, needed in body:
                        if k == "prerequisite":
                            for _k, _op, name in needed:
                                after[name].add(value(body, "id"))
        only_old = with_children(mounted[True], after) - with_children(mounted[False], after)
        for rel, body in shared:
            self.focus(rel, body, value(body, "id") not in only_old)

    def focus(self, rel, body, offered: bool) -> None:
        is_open = offered and not closed(body)
        self.add("focus" if is_open else "closed focus", value(body, "id"), rel, body, is_open)

    def calls(self, body) -> set[Key]:
        found = {(kind, word) for word in words(body) for kind in ("event", "effect")}
        for key, _op, inner in walk(body):
            if inner and (key or "").lower() in STARTERS:
                kind, name = STARTERS[key.lower()]
                found.add((kind, named(inner, name)))
        return {key for key in found if key in self.things}

    def hits(self) -> list[Hit]:
        way = {key: (key[1],) for key in self.roots}
        todo, out = deque(self.roots), []
        while todo:
            key = todo.popleft()
            files: dict[str, str] = {}
            times: Counter[str] = Counter()
            targets: set[Key] = set()
            for rel, body in self.things[key]:
                found = changes(body, self.fold.flags)
                times += found
                files = dict.fromkeys(found, rel) | files
                targets |= self.calls(body)
            out += [Hit(key[1], files[what], what, times[what], way[key]) for what in sorted(times)]
            for target in sorted(targets):
                if target not in way:
                    way[target] = (*way[key], target[1])
                    todo.append(target)
        return out


def preset_flags(package: Package) -> dict[str, bool]:
    """Flags the start itself sets: the ledger of past events and the start of the debt interface."""
    out: dict[str, bool] = {}
    for name in ("DHGE_s38_history_ledger_effect", INIT):
        bodies = package.defs.effects.get(name, ())
        if len(bodies) != 1:
            raise CannotRun(f"{name}: {len(bodies)} definitions")
        out |= {v: True for k, _o, v in walk(tuple(map(raw, bodies[0])))
                if k in ("set_global_flag", "set_country_flag") and isinstance(v, str)}
    return out


def allowed(package: Package) -> dict[tuple[str, str], tuple[int, str]]:
    return WHITELIST | {key: entry for key, entry in HANDOVER.items() if key[0] in package.defs.effects}


def judge(hits: Iterable[Hit], entries: dict[tuple[str, str], tuple[int, str]]) -> list[str]:
    problems, seen = [], set()
    for hit in hits:
        if hit.name == WRITER:
            continue
        seen.add((hit.name, hit.what))
        listed = entries.get((hit.name, hit.what))
        if listed is None:
            problems.append(f"{hit.file}: {hit.name} changes {hit.what}; reached by {' > '.join(hit.way)}")
        elif listed[0] != hit.times:
            problems.append(f"{hit.file}: {hit.name} changes {hit.what} {hit.times} times, listed are {listed[0]}")
    return problems + [f"whitelist: {name} no longer changes {what}" for name, what in entries if (name, what) not in seen]


def call_problems(package: Package, unlisted: dict[int, float] | None = None) -> list[str]:
    """Every call of the debt interface names a listed reason and the change that belongs to it.

    unlisted collects the numbers of TABLE_BLOCKS that are used without an entry, each with its one change.
    """
    problems = []
    unlisted = {} if unlisted is None else unlisted
    listed = REASONS | TABLE_REASONS

    def blocks(nodes):
        yield nodes
        for node in nodes:
            if is_block(node):
                yield from blocks(node.value)

    for rel in package.holding(WRITER.encode(), "common", "events", "history"):
        for nodes in blocks(package.nodes(rel)):
            for i, node in enumerate(nodes):
                if node.key != WRITER or is_block(node):
                    continue
                given = [raw(n)[2][0] for n in nodes[max(0, i - 2):i]
                         if n.key == "set_temp_variable" and is_block(n) and len(n.value) == 1]
                pair = {name: number for name, _op, number in given}
                try:
                    change, reason = float(pair[CHANGE]), int(pair[REASON])
                except (KeyError, TypeError, ValueError):
                    problems.append(f"{rel}: a call without {CHANGE} and {REASON} right before it")
                    continue
                if (reason not in listed and any(reason in block for block in TABLE_BLOCKS.values())
                        and TABLE_FILE.fullmatch(rel) and 0 < abs(change) <= TABLE_LIMIT
                        and unlisted.setdefault(reason, change) == change):
                    continue
                if change not in listed.get(reason, ("", ()))[1]:
                    problems.append(f"{rel}: change {pair[CHANGE]} does not belong to reason {reason}")
    for rel in package.holding(INIT.encode(), "common", "events", "history"):
        if rel != INIT_CALLER and any(node.key == INIT and not is_block(node) for nodes in blocks(package.nodes(rel)) for node in nodes):
            problems.append(f"{rel}: only {INIT_CALLER} may call {INIT}")
    callers = {f"{rel}:{name}" for rel in package.holding(RETURN.encode(), "common", "events", "history")
               for name, node in objects(rel, tuple(map(raw, package.nodes(rel)))).items()
               if node[0] != RETURN and RETURN in words(node)}
    problems += [f"{caller} calls {RETURN} and is not listed" for caller in sorted(callers - RETURN_CALLERS.keys())]
    problems += [f"listed caller {caller} no longer calls {RETURN}" for caller in sorted(RETURN_CALLERS.keys() - callers)]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Look for scripts that change the German debt on the 1938 plot line.")
    parser.add_argument("--list", action="store_true", help="also show the way to every writer that was found")
    args = parser.parse_args(argv)
    try:
        package = Package.of(MOD)
        world = World(package)
        hits = world.hits()
        unlisted: dict[int, float] = {}
        problems = judge(hits, allowed(package)) + call_problems(package, unlisted)
    except (CannotRun, OSError) as problem:
        print(f"[check_start1938_debt] cannot run: {problem}", file=sys.stderr)
        return 2
    if args.list:
        for hit in hits:
            print(f"{hit.what} x{hit.times}: {' > '.join(hit.way)}  ({hit.file})")
    for reason, change in sorted(unlisted.items()):
        print(f"reason {reason} ({change:+g}) is not in TABLE_REASONS yet")
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"[check_start1938_debt] {'FAIL' if problems else 'PASS'}: {len(world.roots)} starting points, "
          f"{len(hits)} writers reached, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
