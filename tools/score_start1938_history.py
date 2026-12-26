"""Score observe runs of the 1938 start on the history line.

    python -X utf8 tools/score_start1938_history.py RUN_DIR [RUN_DIR ...] [--json]

A run passes when every hard condition holds: the history line was taken once by an AI Germany, the game reached 1941,
Czechoslovakia ended and Germany attacked Poland inside their windows, every step came at most once and in order, and
the records show neither a crash nor a new error. The hints only say what looks unusual. A missing record is a failure.
Exit code 0: every run passed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.parse_live_telemetry import _parse_game_date, _pick_primary_log, strip_log_prefixes

D = dt.date
LAST_DAY = D(1941, 1, 1)
PRAGUE = (D(1939, 1, 29), D(1939, 4, 29))
POLAND = (D(1939, 7, 18), D(1939, 10, 16))
STEPS = ("munich", "teschen", "vienna", "prague")
# What the log calls it -> the window in which nobody would wonder.
HINTS = {
    "munich": (D(1938, 9, 29), D(1938, 10, 10)),
    "teschen": (D(1938, 9, 30), D(1938, 10, 15)),
    "vienna": (D(1938, 10, 26), D(1938, 11, 9)),
    "ENG-GER war": (D(1939, 9, 1), D(1939, 11, 30)),
    "FRA-GER war": (D(1939, 9, 1), D(1939, 11, 30)),
    "POL capitulates": (D(1939, 9, 1), D(1939, 12, 31)),
    "FRA capitulates": (D(1940, 5, 1), D(1940, 10, 31)),
    "GER-SOV war": (D(1941, 4, 1), D(1941, 10, 31)),
}
DANZIG_CRISIS = D(1939, 3, 25)


def read_game(log: Path) -> list[tuple[dt.date, str]]:
    """The dated lines after the last start of a 1938 game."""
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    starts = [i for i, line in enumerate(lines) if "Start-date:" in line]
    if not starts or "Start-date: 1938" not in lines[starts[-1]]:
        return []
    found = []
    for line in lines[starts[-1] + 1:]:
        parts = strip_log_prefixes(line)
        day = parts and _parse_game_date(parts[0])
        if day:
            found.append((day, parts[1]))
    return found


def first(lines, pattern: str) -> dt.date | None:
    return next((day for day, text in lines if re.search(pattern, text)), None)


def war(lines, a: str, b: str) -> dt.date | None:
    """Declared, or joined through a faction."""
    return first(lines, rf"DHGE_(?:DECLARE_WAR initiator|WAR root)=(?:{a} (?:target|from)={b}|{b} (?:target|from)={a})\b")


def outside(day: dt.date | None, window) -> str | None:
    """None when the day is inside; otherwise by how much it is not."""
    if day is None:
        return f"never happened (window {window[0]} to {window[1]})"
    late, early = (day - window[1]).days, (window[0] - day).days
    if late > 0:
        return f"{day}, {late} days late"
    return f"{day}, {early} days early" if early > 0 else None


def crashes(run: Path) -> str | None:
    health = run / "health.log"
    dumps = [int(n) for n in re.findall(r"dumpsNew=(\d+)", health.read_text(encoding="utf-8", errors="replace"))] if health.is_file() else []
    if not dumps:
        return "crashes: health.log says nothing about crash dumps"
    return f"crashes: {max(dumps)} new crash dumps" if max(dumps) else None


def unwatched(run: Path, last: dt.date) -> str | None:
    """The watcher may stop long before the game does."""
    seen = re.findall(r"gameDate=([\d.]+)", (run / "health.log").read_text(encoding="utf-8", errors="replace")) if (run / "health.log").is_file() else []
    day = _parse_game_date(seen[-1]) if seen else None
    return f"health.log stops at {day}, the crash count covers no more" if day and (last - day).days > 180 else None


def errors(run: Path) -> str | None:
    check = run / "log_check.json"
    if not check.is_file():
        return "errors: log_check.json is missing, run hoi4_log.py check first"
    verdict = json.loads(check.read_text(encoding="utf-8-sig"))
    if verdict.get("ok") is True and not verdict.get("incomplete"):
        return None
    return f"errors: {verdict.get('verdict', 'log check without a verdict')}"


def score(run: Path) -> dict:
    log, _all = _pick_primary_log(run, "game.log")
    lines = read_game(log) if log else []
    if not lines:
        return {"run": run.name, "passed": False, "failures": ["no 1938 game in the game log"], "hints": [], "dates": {}}
    hist = [(day, m[1], m[2]) for day, text in lines if (m := re.search(r"DHGE_S38_HIST step=(\w+)(.*)", text))]
    acted = [(day, step) for day, step, rest in hist if "skip=" not in rest and "wait=" not in rest]
    counts, days = Counter(step for _day, step in acted), {step: day for day, step in reversed(acted)}
    dates = {step: days.get(step) for step in STEPS} | {
        "CZE annexed": first(lines, r"DHGE_ANNEXED winner=\w+ loser=CZE\b"),
        "GER attacks POL": first(lines, r"DHGE_DECLARE_WAR initiator=GER target=POL\b"),
        "ENG-GER war": war(lines, "ENG", "GER"), "FRA-GER war": war(lines, "FRA", "GER"),
        "POL capitulates": first(lines, r"DHGE_CAPITULATION loser=POL\b"),
        "FRA capitulates": first(lines, r"DHGE_CAPITULATION loser=FRA\b"),
        "GER-SOV war": war(lines, "GER", "SOV"), "last line": max(day for day, _text in lines)}

    failures = []
    starts = [rest for _day, step, rest in hist if step == "start"]
    if len(starts) != 1 or "ai=yes" not in starts[0]:
        failures.append(f"line: the history line must be taken once by an AI Germany, the log has {len(starts)} start lines"
                        + "".join(f" [{rest.strip()}]" for rest in starts))
    if first(lines, "DHGE_S38_NIGHT"):
        failures.append("line: the log has lines of the plot's first night")
    if dates["last line"] < LAST_DAY:
        failures.append(f"length: the log ends on {dates['last line']}, before {LAST_DAY}")
    for name, window in (("CZE annexed", PRAGUE), ("GER attacks POL", POLAND)):
        if wrong := outside(dates[name], window):
            failures.append(f"{name}: {wrong}")
    failures += [f"step {step} acted {n} times" for step, n in counts.items() if n > 1]
    order = [(name, dates[name]) for name in (*STEPS, "CZE annexed", "GER attacks POL") if dates[name]]
    failures += [f"order: {b} ({later}) comes before {a} ({earlier})"
                 for (a, earlier), (b, later) in zip(order, order[1:]) if later < earlier]
    if day := war(lines, "GER", "CZE"):
        failures.append(f"war between Germany and Czechoslovakia on {day}")
    for name in ("ENG-GER war", "FRA-GER war"):
        if dates[name] and (not dates["GER attacks POL"] or dates[name] < dates["GER attacks POL"]):
            failures.append(f"order: {name} ({dates[name]}) comes before Germany attacks Poland")
    failures += [text for text in (crashes(run), errors(run)) if text]

    hints = [f"{name}: {wrong}" for name, window in HINTS.items()
             if (dates[name] or dates["last line"] > window[1]) and (wrong := outside(dates[name], window))]
    crisis = first(lines, r"DHGE_CRISIS_START id=6\b")
    if crisis and crisis <= DANZIG_CRISIS:
        hints.append(f"Danzig crisis: {crisis}, not after {DANZIG_CRISIS}")
    if gap := unwatched(run, dates["last line"]):
        hints.append(gap)
    idle = [f"{step} {rest.strip().split(' date=')[0]} {day}" for day, step, rest in hist if "skip=" in rest or "wait=" in rest]
    return {"run": run.name, "passed": not failures, "failures": failures, "hints": hints, "idle_steps": idle,
            "dates": {name: day and day.isoformat() for name, day in dates.items()}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if missing := [str(run) for run in args.runs if not run.is_dir()]:
        ap.error("no such run: " + ", ".join(missing))
    results = [score(run) for run in args.runs]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for result in results:
            print(f"{'PASS' if result['passed'] else 'FAIL'} {result['run']}")
            for title, key in (("fails", "failures"), ("hint", "hints"), ("idle", "idle_steps")):
                for text in result.get(key, []):
                    print(f"  {title}: {text}")
            for name, day in result["dates"].items():
                print(f"  {name:<16} {day or '-'}")
        print(f"{sum(r['passed'] for r in results)} of {len(results)} runs passed")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
