#!/usr/bin/env python3
"""Generate the history ledger effect of the 1938 start from tools/data/start1938_ledger.json.

The ledger sets the "already happened" flags of events dated before that start. Nothing is written when the data
is malformed, when an object it names is gone or no longer asks for the flag, when a new object asks for one, when
nothing calls the effect, or when a flag named after one country is set for another. A flag that names no country
is only checked for a country that exists.

    python -X utf8 tools/build_start1938_ledger.py           # write the effect file
    python -X utf8 tools/build_start1938_ledger.py --check   # compare with the file on disk, write nothing
"""
from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.pdx_parser import Node, children_of, first_scalar, parse_file, read_text_lossless, walk_nodes  # noqa: E402

DATA = ROOT / "tools/data/start1938_ledger.json"
MOD = ROOT / "mod"
OUT = MOD / "common/scripted_effects/DHGE_s38_ledger_effects.txt"
CALLER = MOD / "common/on_actions/DHGE_00_scenario_on_actions.txt"
READS = {"has_global_flag": "global", "has_country_flag": "country"}
EVENTS = ("country_event", "news_event", "state_event")
REF = re.compile(r"(\S+\.txt):(\d+) ([\w.]+)")
KEYS = {"rows", "scope", "flag", "blocks", "other_readers", "consequence"}
FAMILY = {"from", "to", "line0", "step"}


class LedgerError(ValueError):
    """The data file cannot be turned into an effect."""


class Entry(NamedTuple):
    rows: list
    scope: str                      # "global" or a country tag
    flag: str
    fact: bool                      # closes nothing, later content needs it
    blocks: list[tuple[str, str]]   # (path below mod/, object) that wait for the flag to be absent
    others: list[tuple[str, str]]   # every other object that asks for it


class Reader(NamedTuple):
    kind: str      # "global" or "country"
    file: str
    object: str
    absent: bool   # the object wants the flag to be absent


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _fill(template: str, values: dict[str, int]) -> str:
    for name, value in values.items():
        template = template.replace(f"{{{name}}}", str(value))
    return template


def _refs(flag: str, templates: list[str], values: dict[str, int]) -> list[tuple[str, str]]:
    out = []
    for template in templates:
        ref = REF.fullmatch(_fill(template, values))
        if not ref:
            raise LedgerError(f"{flag}: bad reference {template!r}")
        out.append((ref[1], ref[3]))
    return out


def expand(data: dict) -> list[Entry]:
    """The flags in data order, with the {n} families written out."""
    out: dict[tuple[str, str], Entry] = {}
    for raw in data["flags"]:
        name = raw.get("flag", "?")
        keys = set(raw) - {"kind"}
        if keys not in (KEYS, KEYS | FAMILY):
            raise LedgerError(f"{name}: wrong keys {sorted(raw)}")
        if raw.get("kind", "fact") != "fact" or not raw["rows"] or not raw["consequence"]:
            raise LedgerError(f"{name}: bad kind, no rows or no consequence")
        if not re.fullmatch(r"global|[A-Z][A-Z0-9]{2}", raw["scope"]):
            raise LedgerError(f"{name}: bad scope {raw['scope']!r}")
        if ("kind" in raw) == bool(raw["blocks"]):
            raise LedgerError(f"{name}: a fact closes nothing, every other flag closes something")
        family = [{}]
        if "from" in raw:
            family = [{"n": n, "line": raw["line0"] + raw["step"] * n} for n in range(raw["from"], raw["to"] + 1)]
        if not family:
            raise LedgerError(f"{name}: empty range")
        for values in family:
            flag = _fill(name, values)
            if not re.fullmatch(r"\w+", flag):
                raise LedgerError(f"{name}: bad flag name")
            if (raw["scope"], flag) in out:
                raise LedgerError(f"{raw['scope']} {flag}: listed twice")
            out[raw["scope"], flag] = Entry(raw["rows"], raw["scope"], flag, "kind" in raw,
                                            _refs(flag, raw["blocks"], values),
                                            _refs(flag, raw["other_readers"], values))
    if not out:
        raise LedgerError("no flags")
    return list(out.values())


def country_tags() -> set[str]:
    return {node.key for path in sorted((MOD / "common/country_tags").glob("*.txt")) for node in parse_file(path)}


def wrong_names(effect: str, entries: list[Entry], tags: set[str]) -> list[str]:
    """Names that are well formed but reach nothing, or reach the wrong country."""
    out = []
    if not any(n.key == effect and n.value == "yes" for n in walk_nodes(parse_file(CALLER))):
        out.append(f"{CALLER.name} does not call {effect!r}")
    for scope, flag in ((e.scope, e.flag) for e in entries if e.scope != "global"):
        named = {part.upper() for part in flag.split("_")} & tags
        if scope not in tags:
            out.append(f"{flag}: there is no country {scope}")
        elif named and scope not in named:
            out.append(f"{flag}: set for {scope}, but named after {', '.join(sorted(named))}")
    return out


def flag_of(node: Node) -> str | None:
    return first_scalar(node.value, "flag") if isinstance(node.value, list) else node.value


def descend(nodes: list[Node], above: tuple[Node, ...] = ()) -> Iterator[tuple[Node, tuple[Node, ...]]]:
    for node in nodes:
        yield node, above
        yield from descend(children_of(node), (*above, node))


def owner(rel: str, above: tuple[Node, ...]) -> str:
    """Event, focus or decision a condition belongs to; for a pulse, the event its innermost 'if' fires."""
    for node in above:
        if node.key in (*EVENTS, "focus", "shared_focus") and first_scalar(children_of(node), "id"):
            return first_scalar(children_of(node), "id")
    if rel.startswith("common/decisions/") and len(above) > 1:
        return above[1].key
    if rel.endswith("DHGE_crisis_engine.txt"):
        return above[0].key
    for node in reversed(above):
        if node.key == "if":
            fired = [first_scalar(children_of(n), "id") for n in walk_nodes(children_of(node)) if n.key in EVENTS]
            if fired:
                return fired[0]
    return above[0].key


def readers(names: set[str]) -> dict[str, list[Reader]]:
    """Every condition in common/ and events/ that asks for one of the flags."""
    out: dict[str, list[Reader]] = {name: [] for name in names}
    for folder in ("common", "events"):
        for path in sorted((MOD / folder).rglob("*.txt")):
            if names.isdisjoint(re.findall(r"\w+", read_text_lossless(path)[0])):
                continue
            rel = path.relative_to(MOD).as_posix()
            for node, above in descend(parse_file(path)):
                if node.key in READS and flag_of(node) in names:
                    absent = sum(n.key == "NOT" for n in above) % 2 == 1
                    out[flag_of(node)].append(Reader(READS[node.key], rel, owner(rel, above), absent))
    return out


def problems(entries: list[Entry], found: dict[str, list[Reader]]) -> list[str]:
    out = []
    for entry in entries:
        kind = "global" if entry.scope == "global" else "country"
        asking = found[entry.flag]
        if not asking:
            out.append(f"{entry.flag}: nothing reads it any more")
            continue
        for rel, obj in entry.blocks:
            if Reader(kind, rel, obj, True) not in asking:
                out.append(f"{entry.flag}: {obj} in {rel} is gone or does not wait for this {kind} flag")
        for rel, obj in entry.others:
            if not any(r[:3] == (kind, rel, obj) for r in asking):
                out.append(f"{entry.flag}: {obj} in {rel} is gone or does not read this {kind} flag")
        known = {*entry.blocks, *entry.others}
        # A global and a country flag of the same name are two flags.
        out += [f"{entry.flag}: {obj} in {rel} reads it but is not in the data"
                for rel, obj in sorted({(r.file, r.object) for r in asking if r.kind == kind} - known)]
    return out


def closes(entry: Entry) -> str:
    objects = list(dict.fromkeys(obj for _, obj in (entry.others if entry.fact else entry.blocks)))
    more = f" and {len(objects) - 6} more" if len(objects) > 6 else ""
    objects = objects[:6]
    stem = objects[0].rpartition("_")[0]
    text = ", ".join([objects[0], *(o.removeprefix(stem) if o.rpartition("_")[0] == stem else o for o in objects[1:])])
    return f"closes nothing: {text}{more} needs it" if entry.fact else text + more


def open_missions(entries: list[Entry], mod: Path = MOD) -> list[str]:
    """Listed missions that lack the guard. The game activates missions before on_startup, so the flag alone is too late."""
    out = []
    listed = {ref for e in entries for ref in e.blocks if ref[0].startswith("common/decisions/")}
    for rel in sorted({rel for rel, _ in listed}):
        for mission in (n for category in parse_file(mod / rel) for n in children_of(category)):
            activation = next((children_of(n) for n in children_of(mission) if n.key == "activation"), None)
            if activation is None or (rel, mission.key) not in listed:
                continue
            if not any(n.key == "NOT" and [(c.key, c.value) for c in children_of(n)] == [("DHGE_start_1938", "yes")] for n in activation):
                out.append(f"{mission.key} in {rel}: its activation needs NOT = {{ DHGE_start_1938 = yes }}")
    return out


def render(name: str, entries: list[Entry]) -> str:
    out = [
        "# Generated by tools/build_start1938_ledger.py from tools/data/start1938_ledger.json. Edit the data, not this file.",
        "# Marks what happened before 28 September 1938 as done, so that start does not replay it.",
        "# Called once, from DHGE_00_scenario_on_actions.txt. The note after each flag names what it closes.",
        "",
        f"{name} = {{",
        *(f"\tset_global_flag = {e.flag} # {closes(e)}" for e in entries if e.scope == "global"),
        "",
    ]
    for tag in sorted({e.scope for e in entries} - {"global"}):
        out += [
            f"\t{tag} = {{", "\t\tif = {", "\t\t\tlimit = { exists = yes }",
            *(f"\t\t\tset_country_flag = {e.flag} # {closes(e)}" for e in entries if e.scope == tag),
            "\t\t}", "\t}",
        ]
    return "\n".join([*out, "}", ""])


def main() -> int:
    try:
        data = load()
        effect, entries = data["effect"], expand(data)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:  # malformed JSON, or JSON of another shape
        print(f"[build_start1938_ledger] FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    wrong = wrong_names(effect, entries, country_tags()) + problems(entries, readers({e.flag for e in entries}))
    wrong += open_missions(entries)
    if wrong:
        print("\n".join(f"[build_start1938_ledger] FAIL: {w}" for w in wrong), file=sys.stderr)
        return 1
    OUT.write_text(render(effect, entries), encoding="utf-8", newline="\n")
    print(f"[build_start1938_ledger] {len(entries)} flags")
    return 0


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate the history ledger effect of the 1938 start.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the file on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("build_start1938_ledger", main, ROOT)
    return main()


if __name__ == "__main__":
    raise SystemExit(_cli())
