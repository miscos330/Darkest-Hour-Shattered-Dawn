"""Parse Darkest Hour: Shattered Dawn live observer run telemetry into Markdown.

Usage:
    python -X utf8 tools/parse_live_telemetry.py <run_dir> [--top 15] [--output summary.md]

Reads:
    - observe_monitor.tsv        (wall clock + game_date -> yearly & overall days/min)
    - logs_startup/error.log     (cold startup error count & top entries)
    - logs_*/error.log           (latest/largest runtime error.log -> top errors & AI command drops)
    - logs_*/game.log            (DHGE_TELEMETRY_ANNUAL, DHGE_TELEMETRY_MONEY, DHGE_SE_FIRED,
                                  and DHGE_CAPITULATION events)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_LOG_PREFIX_RE = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\]\[([^\]]+)\]:\s*(.*)$")
_GAME_DATE_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})(?:\.\d{2})?$")
_KV_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)")
_ANNUAL_TAG_RE = re.compile(r"\b([A-Z][A-Z0-9]{2})\s+divs=")
_AI_INVALID_CMD_RE = re.compile(r"AI tried to post an invalid command:\s*([A-Za-z0-9_.\-]+)", re.I)
_DROPPED_CMD_RE = re.compile(r"Dropped command:\s*([A-Za-z0-9_.\-]+)", re.I)
_REJECTED_CMD_RE = re.compile(r"rejected[^:]*command[^:]*:\s*([A-Za-z0-9_.\-]+)", re.I)
_TICK_NORM_RE = re.compile(r",?\s*tick:\s*\d+")

_V302_TELEMETRY_PREFIXES: tuple[str, ...] = (
    "DHGE_DECLARE_WAR",
    "DHGE_NUKE_DROP",
    "DHGE_RK_CREATED",
    "DHGE_RK_UPGRADED",
    "DHGE_N4A_",
    "DHGE_AI_TPL_GER",
    "DHGE_AI_TPL_ERA",
    "DHGE_ITA_ARMISTICE",
    "DHGE_SCW_PHASE",
    "DHGE_COLLAB_CREATED",
    "DHGE_PMC_ESTABLISHED",
    "DHGE_NONBELLIG",
    "DHGE_JAP_GER_FRATRICIDE_FIXED",
    "DHGE_FIN_CONTINUATION_WAR",
    "DHGE_TRIPARTITE_WAR_USA",
    "DHGE_FFL_AEF_RALLIED",
    "DHGE_VICHY_DAKAR",
    "DHGE_FFL_GABON",
    "DHGE_FFL_LEVANT",
    "DHGE_ALLIES_MADAGASCAR",
    "DHGE_ALLIES_TORCH_RALLY",
    "DHGE_GER_HIST_LAW",
    "DHGE_GER_NAVAL_PIVOT_ACTIVE",
    "DHGE_MIDEAST_BREAKTHROUGH_DETECTED",
    "DHGE_MIDEAST_PER_RESPONSE",
    "DHGE_MIDEAST_TUR_RESPONSE",
    "DHGE_ACT2_SCENARIO",
    "DHGE_ORPHAN_TAG_CLEANUP",
    "DHGE_NW_WARLORD_RALLY",
    "DHGE_CASE_ANTON_MBF_EXPANDED",
    "DHGE_CASE_ANTON_BASE_TRIGGERED",
    "DHGE_PRESET_APPLIED",
    "DHGE_CABINET_PROMOTED",
    "DHGE_PUPPET_DEEPENED",
    "DHGE_HISTORICAL_RAID",
    "DHGE_TREATY_CONFERENCE",
    "DHGE_SSR_EVENT",
    "DHGE_SPHERE_EVENT",
    "DHGE_CABINET_POLITICS",
    "DHGE_PARTISAN_OP",
    "DHGE_CW_CRISIS",
    "DHGE_SPACE_RACE",
    "DHGE_CW_ECON",
    "DHGE_GER_OVERHAUL",
)


def strip_log_prefixes(raw_line: str) -> tuple[str, str] | None:
    """Strip repeated leading `[HH:MM:SS][<date_or_ctx>]: ` prefixes, returning (innermost_date_tok, payload)."""
    cur = raw_line
    date_tok: str | None = None
    while True:
        m = _LOG_PREFIX_RE.match(cur)
        if not m:
            break
        date_tok = m.group(2)
        cur = m.group(3)
    if date_tok is None:
        return None
    return date_tok, cur


def _parse_hms(text: str) -> int | None:
    parts = text.strip().split(":")
    if len(parts) != 3:
        return None
    try:
        h, m, s = (int(p) for p in parts)
    except ValueError:
        return None
    return h * 3600 + m * 60 + s


def _parse_game_date(text: str) -> dt.date | None:
    m = _GAME_DATE_RE.match(text.strip())
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _pick_primary_log(run_dir: Path, filename: str) -> tuple[Path | None, list[Path]]:
    """Return (primary_runtime_log, all_non_startup_logs) preferring logs_final/<filename>."""
    candidates = sorted(
        p
        for p in run_dir.glob(f"logs_*/{filename}")
        if p.is_file() and p.parent.name != "logs_startup"
    )
    if not candidates:
        return None, []
    for p in candidates:
        if p.parent.name == "logs_final":
            return p, candidates
    primary = max(candidates, key=lambda p: (p.stat().st_size, p.parent.name))
    return primary, candidates


def parse_monitor_tsv(tsv_path: Path) -> dict:
    """Parse observe_monitor.tsv and compute yearly & overall in-game days/minute."""
    if not tsv_path.is_file():
        return {"present": False, "rows": 0, "yearly": [], "overall": None}

    samples: list[tuple[float, dt.date]] = []
    day_offset = 0
    prev_sec: int | None = None
    row_count = 0

    with tsv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            row_count += 1
            sec = _parse_hms(row.get("wall", "") or "")
            gdate = _parse_game_date(row.get("game_date", "") or "")
            if sec is None:
                continue
            if prev_sec is not None and sec < prev_sec - 60:
                day_offset += 86400
            prev_sec = sec
            if gdate is not None:
                samples.append(((day_offset + sec) / 60.0, gdate))

    if len(samples) < 2:
        return {
            "present": True,
            "rows": row_count,
            "samples": len(samples),
            "yearly": [],
            "overall": None,
            "first_date": samples[0][1].isoformat() if samples else None,
            "last_date": samples[-1][1].isoformat() if samples else None,
        }

    year_days: dict[int, float] = defaultdict(float)
    year_mins: dict[int, float] = defaultdict(float)
    for (t0, d0), (t1, d1) in zip(samples, samples[1:]):
        dm = t1 - t0
        dd = (d1 - d0).days
        if dm <= 0 or dd < 0:
            continue
        if d0.year == d1.year:
            year_days[d0.year] += dd
            year_mins[d0.year] += dm
        else:
            # Split elapsed time proportionally across year boundaries
            total_dd = max(dd, 1)
            cur = d0
            while cur < d1:
                nxt_year = dt.date(cur.year + 1, 1, 1)
                seg_end = min(nxt_year, d1)
                seg_dd = (seg_end - cur).days
                year_days[cur.year] += seg_dd
                year_mins[cur.year] += dm * (seg_dd / total_dd)
                cur = seg_end

    yearly = []
    for yr in sorted(year_mins):
        mins = year_mins[yr]
        days = year_days[yr]
        yearly.append(
            {
                "year": yr,
                "days": round(days, 1),
                "minutes": round(mins, 2),
                "d_per_min": round(days / mins, 2) if mins > 0 else 0.0,
            }
        )

    tot_mins = samples[-1][0] - samples[0][0]
    tot_days = (samples[-1][1] - samples[0][1]).days
    overall = {
        "first_date": samples[0][1].isoformat(),
        "last_date": samples[-1][1].isoformat(),
        "days": tot_days,
        "minutes": round(tot_mins, 2),
        "d_per_min": round(tot_days / tot_mins, 2) if tot_mins > 0 else 0.0,
    }
    return {
        "present": True,
        "rows": row_count,
        "samples": len(samples),
        "yearly": yearly,
        "overall": overall,
    }


def parse_error_log(path: Path | None) -> dict:
    """Parse a HOI4 error.log for total/startup/runtime line counts, top messages, and AI commands."""
    if path is None or not path.is_file():
        return {
            "present": False,
            "path": None,
            "total_lines": 0,
            "startup_lines": 0,
            "runtime_lines": 0,
            "top_all": Counter(),
            "top_runtime": Counter(),
            "ai_commands": Counter(),
        }

    total = 0
    startup = 0
    runtime = 0
    top_all: Counter[str] = Counter()
    top_runtime: Counter[str] = Counter()
    ai_commands: Counter[str] = Counter()

    for raw_line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        total += 1
        stripped = strip_log_prefixes(line)
        if stripped is not None:
            date_tok, msg = stripped[0], stripped[1].strip()
        else:
            date_tok, msg = "no_game_date", line

        norm_msg = _TICK_NORM_RE.sub("", msg)
        top_all[norm_msg] += 1
        is_rt = bool(_GAME_DATE_RE.match(date_tok))
        if is_rt:
            runtime += 1
            top_runtime[norm_msg] += 1
        else:
            startup += 1

        mi = _AI_INVALID_CMD_RE.search(msg)
        if mi:
            ai_commands[f"invalid:{mi.group(1)}"] += 1
            continue
        md = _DROPPED_CMD_RE.search(msg)
        if md:
            ai_commands[f"dropped:{md.group(1)}"] += 1
            continue
        mr = _REJECTED_CMD_RE.search(msg)
        if mr:
            ai_commands[f"rejected:{mr.group(1)}"] += 1

    return {
        "present": True,
        "path": path,
        "total_lines": total,
        "startup_lines": startup,
        "runtime_lines": runtime,
        "top_all": top_all,
        "top_runtime": top_runtime,
        "ai_commands": ai_commands,
    }


def parse_game_log(path: Path | None) -> dict:
    """Parse game.log for DHGE telemetry markers and capitulations."""
    if path is None or not path.is_file():
        return {
            "present": False,
            "path": None,
            "annual": [],
            "money": [],
            "super_events": [],
            "capitulations": [],
            "v302_markers": Counter(),
        }

    annual: list[dict] = []
    money: list[dict] = []
    super_events: list[tuple[str, str]] = []
    capitulations: list[dict] = []
    v302_markers: Counter[str] = Counter()

    for raw_line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        stripped = strip_log_prefixes(raw_line)
        if stripped is None:
            continue
        date_tok, msg = stripped
        year = date_tok[:4] if _GAME_DATE_RE.match(date_tok) else "?"
        short_date = date_tok[:10] if _GAME_DATE_RE.match(date_tok) else date_tok

        if msg.startswith("DHGE_TELEMETRY_ANNUAL"):
            tm = _ANNUAL_TAG_RE.search(msg)
            tag = tm.group(1) if tm else "?"
            kv = dict(_KV_RE.findall(msg[tm.start() :] if tm else msg))
            annual.append({"year": year, "date": short_date, "tag": tag, **kv})
        elif msg.startswith("DHGE_TELEMETRY_MONEY"):
            idx = msg.find("tag=")
            kv = dict(_KV_RE.findall(msg[idx:] if idx >= 0 else msg))
            money.append({"year": year, "date": short_date, **kv})
        elif msg.startswith("DHGE_SE_FIRED"):
            kv = dict(_KV_RE.findall(msg))
            super_events.append((short_date, kv.get("id", "?")))
        elif msg.startswith("DHGE_CAPITULATION"):
            kv = dict(_KV_RE.findall(msg))
            capitulations.append(
                {
                    "date": short_date,
                    "loser": kv.get("loser", "?"),
                    "winner": kv.get("winner", "?"),
                }
            )
        else:
            for pfx in _V302_TELEMETRY_PREFIXES:
                if msg.startswith(pfx):
                    v302_markers[pfx] += 1
                    break

    return {
        "present": True,
        "path": path,
        "annual": annual,
        "money": money,
        "super_events": super_events,
        "capitulations": capitulations,
        "v302_markers": v302_markers,
    }


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("`", "'")


def render_markdown(run_dir: Path, top_n: int = 15) -> str:
    """Parse all supported artifacts under run_dir and return a concise Markdown report."""
    mon = parse_monitor_tsv(run_dir / "observe_monitor.tsv")
    startup_err = parse_error_log(run_dir / "logs_startup" / "error.log")
    rt_err_path, all_err_logs = _pick_primary_log(run_dir, "error.log")
    rt_err = parse_error_log(rt_err_path)
    game_log_path, all_game_logs = _pick_primary_log(run_dir, "game.log")
    glog = parse_game_log(game_log_path)

    out: list[str] = [f"# Live Telemetry Summary — `{run_dir.name}`", ""]
    out.append(f"- **Run dir**: `{run_dir}`")
    out.append(
        f"- **Log snapshots**: startup={'yes' if startup_err['present'] else 'no'}, "
        f"error.log={len(all_err_logs)} (primary: `{rt_err_path.relative_to(run_dir).as_posix() if rt_err_path else 'none'}`), "
        f"game.log={len(all_game_logs)} (primary: `{game_log_path.relative_to(run_dir).as_posix() if game_log_path else 'none'}`)"
    )
    if mon.get("overall"):
        ov = mon["overall"]
        out.append(
            f"- **Span & speed**: `{ov['first_date']}` -> `{ov['last_date']}` "
            f"(`{ov['days']}` days in `{ov['minutes']:.2f}` min, **`{ov['d_per_min']:.2f} d/min`**)"
        )
    out.append(
        f"- **Startup errors**: `{startup_err['total_lines']}` | "
        f"**Runtime error lines**: `{rt_err['runtime_lines']}` (total in primary log: `{rt_err['total_lines']}`) | "
        f"**AI invalid/dropped commands**: `{sum(rt_err['ai_commands'].values())}`"
    )
    out.append(
        f"- **`DHGE_SE_FIRED`**: **`{len(glog['super_events'])}`** | "
        f"**Capitulations**: **`{len(glog['capitulations'])}`** | "
        f"**`DHGE_TELEMETRY_ANNUAL` rows**: `{len(glog['annual'])}` | "
        f"**`DHGE_TELEMETRY_MONEY` rows**: `{len(glog['money'])}`"
    )
    out.append("")

    # 1. Yearly Speed
    out.append("## 1. Yearly Simulation Speed (`observe_monitor.tsv`)")
    if mon["yearly"]:
        out.append("| Year | Game Days | Wall Min | d/min |")
        out.append("|---:|---:|---:|---:|")
        for row in mon["yearly"]:
            out.append(
                f"| {row['year']} | {row['days']:.1f} | {row['minutes']:.2f} | **{row['d_per_min']:.2f}** |"
            )
    else:
        out.append("_No multi-sample `observe_monitor.tsv` speed data found._")
    out.append("")

    # 2. DHGE_TELEMETRY_ANNUAL
    out.append("## 2. Annual Major Telemetry (`DHGE_TELEMETRY_ANNUAL`)")
    if glog["annual"]:
        out.append("| Year | TAG | divs | mil | civ | dock | mp | air | coal | coal_p |")
        out.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in glog["annual"]:
            out.append(
                f"| {r['year']} | {r['tag']} | {r.get('divs', '-')} | {r.get('mil', '-')} | "
                f"{r.get('civ', '-')} | {r.get('dock', '-')} | {r.get('mp', '-')} | "
                f"{r.get('air', '-')} | {r.get('coal', '-')} | {r.get('coal_p', '-')} |"
            )
    else:
        out.append("_No `DHGE_TELEMETRY_ANNUAL` rows found._")
    out.append("")

    # 3. DHGE_TELEMETRY_MONEY
    out.append("## 3. Fiscal & Upkeep Telemetry (`DHGE_TELEMETRY_MONEY`)")
    if glog["money"]:
        cols = ["tag", "money", "inf", "ships", "planes"]
        extra_cols = [
            k
            for k in glog["money"][0]
            if k not in ("year", "date", *cols)
        ]
        all_cols = cols + extra_cols[:4]
        out.append("| Date | " + " | ".join(all_cols) + " |")
        out.append("|---|" + "|".join("---:" if c != "tag" else "---" for c in all_cols) + "|")
        for r in glog["money"]:
            out.append(f"| {r['date']} | " + " | ".join(str(r.get(c, "-")) for c in all_cols) + " |")
    else:
        out.append("_0 `DHGE_TELEMETRY_MONEY` rows logged (added in v2.4.1+)._")
    out.append("")

    # 4. Super Events Fired
    out.append(f"## 4. Super Events Fired (`DHGE_SE_FIRED`: {len(glog['super_events'])})")
    if glog["super_events"]:
        out.append("| Date | Super Event ID |")
        out.append("|---|---:|")
        for sdate, sid in glog["super_events"]:
            out.append(f"| {sdate} | #{sid} |")
    else:
        out.append("_0 Super Events logged._")
    out.append("")

    # 5. Key Capitulations
    out.append(f"## 5. Capitulations ({len(glog['capitulations'])})")
    if glog["capitulations"]:
        out.append("| Date | Loser | Winner |")
        out.append("|---|---|---|")
        for c in glog["capitulations"]:
            out.append(f"| {c['date']} | {c['loser']} | {c['winner']} |")
    else:
        out.append("_0 capitulations logged._")
    out.append("")

    # 5b. v3.0.2/v3.0.3 Event & System Telemetry Markers
    v302_m: Counter[str] = glog.get("v302_markers", Counter())
    if v302_m:
        out.append(f"## 5b. Extended Telemetry Markers ({sum(v302_m.values())})")
        out.append("| Marker | Count |")
        out.append("|---|---:|")
        for pfx in _V302_TELEMETRY_PREFIXES:
            if v302_m.get(pfx, 0):
                out.append(f"| `{pfx}` | {v302_m[pfx]} |")
        out.append("")

    # 6. AI Rejected / Dropped Commands
    total_ai = sum(rt_err["ai_commands"].values())
    out.append(f"## 6. AI Invalid / Dropped / Rejected Commands ({total_ai})")
    if rt_err["ai_commands"]:
        out.append("| Count | Command |")
        out.append("|---:|---|")
        for cmd, cnt in rt_err["ai_commands"].most_common(top_n):
            out.append(f"| {cnt} | `{_md_escape(cmd)}` |")
    else:
        out.append("_0 AI invalid/dropped/rejected commands found._")
    out.append("")

    # 7. Top Runtime error.log Entries
    out.append(f"## 7. Top Runtime `error.log` Entries (top {top_n} of {len(rt_err['top_runtime'])} unique)")
    if rt_err["top_runtime"]:
        out.append("| Count | Message |")
        out.append("|---:|---|")
        for msg, cnt in rt_err["top_runtime"].most_common(top_n):
            out.append(f"| {cnt} | `{_md_escape(msg[:140])}` |")
    else:
        out.append("_0 runtime error lines found._")
    out.append("")

    # 8. Startup error.log snapshot
    if startup_err["present"]:
        out.append(
            f"## 8. Cold Startup `error.log` Top Entries "
            f"({startup_err['total_lines']} lines, {len(startup_err['top_all'])} unique)"
        )
        if startup_err["top_all"]:
            out.append("| Count | Message |")
            out.append("|---:|---|")
            for msg, cnt in startup_err["top_all"].most_common(min(top_n, 10)):
                out.append(f"| {cnt} | `{_md_escape(msg[:140])}` |")
        else:
            out.append("_0 startup error lines._")
        out.append("")

    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize a live HOI4 observer run directory into Markdown.")
    parser.add_argument("run_dir", type=Path, help="Path to observer run directory (e.g. tests/runs/20261205_v240_live2)")
    parser.add_argument("--top", type=int, default=15, help="Max top error/command rows to print (default: 15)")
    parser.add_argument("--output", type=Path, default=None, help="Optional file path to write Markdown output")
    args = parser.parse_args(argv)

    if not args.run_dir.is_dir():
        print(f"[ERROR] Run directory not found: {args.run_dir}", file=sys.stderr)
        return 1

    md = render_markdown(args.run_dir, top_n=max(1, args.top))
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"[OK] Wrote telemetry summary to {args.output} ({len(md)} chars)")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
