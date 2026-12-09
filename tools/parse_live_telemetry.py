"""Parse Darkest Hour: Shattered Dawn live observer run telemetry into Markdown or Telemetry 2.0 Scorecard.

Usage:
    python -X utf8 tools/parse_live_telemetry.py <run_dir> [--top 15] [--output summary.md]
    python -X utf8 tools/parse_live_telemetry.py <run_dir> --scorecard [--milestones tools/historical_milestones.json] [--json]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_DEFAULT_MILESTONES_PATH = _SCRIPT_DIR / "historical_milestones.json"

_LOG_PREFIX_RE = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\]\[([^\]]+)\]:\s*(.*)$")
_GAME_DATE_RE = re.compile(r"^(\d{4})[.\-](\d{2})[.\-](\d{2})(?:\.(\d{2}))?$")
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
    "DHGE_COLLAB_FOUNDED",
    "DHGE_AXIS_PUPPET_CREATED",
    "DHGE_AXIS_PUPPET_DIAG",
    "DHGE_TELEMETRY_FUEL",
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
    "DHGE_CN_RESISTANCE",
    "DHGE_NAJ_WARTIME_UPRISING",
    "DHGE_PRC_GUERRILLA_UNDERGROUND",
    "DHGE_BUTTERFLY_ACTIVE",
    "DHGE_LIBERATED_TAG_CLEANED",
    "DHGE_ITA_COLONY_RESTORED",
    "DHGE_AOI_EAST_AFRICA_RESTORED",
    "DHGE_TELEMETRY_MED",
    "DHGE_TELEMETRY_VICHY_ARMY",
    "DHGE_CW2_CRISIS",
    "DHGE_UNSC_RES",
    "DHGE_PX_SETTLE",
    "DHGE_CW2_JOINT_FOCUS",
    "DHGE_CW2_TRACK_INIT",
    "DHGE_DESIGNER_INIT",
    "DHGE_PERF_SNAP",
    "DHGE_CW3_CRISIS",
    "DHGE_2ACW_EVENT",
    "DHGE_RESCUE_RAID",
    "DHGE_ECON4_INIT",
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


def _parse_game_datetime_hours(text: str) -> tuple[dt.date, int] | None:
    m = _GAME_DATE_RE.match(text.strip())
    if not m:
        return None
    try:
        d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        h = int(m.group(4)) if m.group(4) is not None else 0
        return d, max(0, min(23, h))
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
    """Parse game.log for DHGE telemetry markers, wars, puppets, collabs, fuel, and capitulations."""
    if path is None or not path.is_file():
        return {
            "present": False,
            "path": None,
            "annual": [],
            "money": [],
            "fuel": [],
            "wars": [],
            "puppets": [],
            "collabs": [],
            "super_events": [],
            "capitulations": [],
            "perf_snaps": [],
            "butterfly_presets": [],
            "oos_lines": [],
            "v302_markers": Counter(),
            "first_date": None,
            "last_date": None,
        }

    annual: list[dict] = []
    money: list[dict] = []
    fuel: list[dict] = []
    wars: list[dict] = []
    puppets: list[dict] = []
    collabs: list[dict] = []
    super_events: list[tuple[str, str]] = []
    capitulations: list[dict] = []
    perf_snaps: list[dict] = []
    butterfly_presets: list[str] = []
    oos_lines: list[str] = []
    v302_markers: Counter[str] = Counter()
    first_date: str | None = None
    last_date: str | None = None

    for raw_line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        stripped = strip_log_prefixes(raw_line)
        if stripped is None:
            continue
        date_tok, msg = stripped
        is_gdate = bool(_GAME_DATE_RE.match(date_tok))
        year = date_tok[:4] if is_gdate else "?"
        short_date = date_tok[:10].replace(".", "-") if is_gdate else date_tok
        dotted_date = date_tok[:10] if is_gdate else date_tok
        if is_gdate:
            if first_date is None:
                first_date = short_date
            last_date = short_date

        if msg.startswith("DHGE_TELEMETRY_ANNUAL"):
            tm = _ANNUAL_TAG_RE.search(msg)
            tag = tm.group(1) if tm else "?"
            kv = dict(_KV_RE.findall(msg[tm.start() :] if tm else msg))
            annual.append({"year": year, "date": dotted_date, "tag": tag, **kv})
        elif msg.startswith("DHGE_TELEMETRY_MONEY"):
            idx = msg.find("tag=")
            kv = dict(_KV_RE.findall(msg[idx:] if idx >= 0 else msg))
            money.append({"year": year, "date": dotted_date, **kv})
        elif msg.startswith("DHGE_TELEMETRY_FUEL"):
            idx = msg.find("tag=")
            kv = dict(_KV_RE.findall(msg[idx:] if idx >= 0 else msg))
            fuel.append({"year": year, "date": dotted_date, **kv})
            v302_markers["DHGE_TELEMETRY_FUEL"] += 1
        elif msg.startswith("DHGE_SE_FIRED"):
            kv = dict(_KV_RE.findall(msg))
            super_events.append((dotted_date, kv.get("id", "?")))
        elif msg.startswith("DHGE_CAPITULATION"):
            kv = dict(_KV_RE.findall(msg))
            capitulations.append(
                {
                    "date": dotted_date,
                    "iso_date": short_date,
                    "loser": kv.get("loser", "?"),
                    "winner": kv.get("winner", "?"),
                }
            )
        elif msg.startswith("DHGE_DECLARE_WAR"):
            kv = dict(_KV_RE.findall(msg))
            wars.append(
                {
                    "date": dotted_date,
                    "iso_date": short_date,
                    "initiator": kv.get("initiator", "?"),
                    "target": kv.get("target", "?"),
                }
            )
            v302_markers["DHGE_DECLARE_WAR"] += 1
        elif msg.startswith("DHGE_AXIS_PUPPET_CREATED"):
            kv = dict(_KV_RE.findall(msg))
            puppets.append({"date": dotted_date, "iso_date": short_date, **kv})
            v302_markers["DHGE_AXIS_PUPPET_CREATED"] += 1
        elif msg.startswith("DHGE_COLLAB_FOUNDED"):
            kv = dict(_KV_RE.findall(msg))
            collabs.append({"date": dotted_date, "iso_date": short_date, **kv})
            v302_markers["DHGE_COLLAB_FOUNDED"] += 1
        elif msg.startswith("DHGE_PERF_SNAP"):
            kv = dict(_KV_RE.findall(msg))
            perf_snaps.append({"year": year, "date": dotted_date, **kv})
            v302_markers["DHGE_PERF_SNAP"] += 1
        elif msg.startswith("DHGE_BUTTERFLY_ACTIVE"):
            kv = dict(_KV_RE.findall(msg))
            if kv.get("preset"):
                butterfly_presets.append(kv["preset"])
            v302_markers["DHGE_BUTTERFLY_ACTIVE"] += 1
        else:
            if "Out of Sync" in msg or "OOS" in msg.split():
                oos_lines.append(f"{dotted_date}: {msg[:140]}")
            for pfx in _V302_TELEMETRY_PREFIXES:
                if msg.startswith(pfx):
                    v302_markers[pfx] += 1
                    break

    return {
        "present": True,
        "path": path,
        "annual": annual,
        "money": money,
        "fuel": fuel,
        "wars": wars,
        "puppets": puppets,
        "collabs": collabs,
        "super_events": super_events,
        "capitulations": capitulations,
        "perf_snaps": perf_snaps,
        "butterfly_presets": butterfly_presets,
        "oos_lines": oos_lines,
        "v302_markers": v302_markers,
        "first_date": first_date,
        "last_date": last_date,
    }


def parse_dual_track_speed(run_dir: Path, game_log_path: Path | None) -> dict:
    """Dual-track simulation speed: Track 1 hoi4_perf_accel_days.csv; Track 2 observe_monitor.tsv or game.log (dt<=20s)."""
    csv_cands = sorted(run_dir.rglob("hoi4_perf_accel_days.csv"))
    for csv_fp in csv_cands:
        try:
            with csv_fp.open("r", encoding="utf-8-sig", errors="replace") as fh:
                rows = list(csv.DictReader(fh))
        except Exception:
            rows = []
        day_ms: list[tuple[dt.date | None, float]] = []
        for r in rows:
            val_s = r.get("ms") or r.get("duration_ms") or r.get("elapsed_ms") or ""
            d_s = r.get("date") or r.get("game_date") or ""
            try:
                ms_v = float(val_s)
            except ValueError:
                continue
            day_ms.append((_parse_game_date(d_s), ms_v))
        if day_ms:
            vals = sorted(v for _, v in day_ms)
            n = len(vals)
            avg_ms = sum(vals) / n
            d_per_min = round(60000.0 / avg_ms, 2) if avg_ms > 0 else 0.0
            p50 = round(vals[int(0.50 * (n - 1))], 2)
            p95 = round(vals[int(0.95 * (n - 1))], 2)
            p99 = round(vals[int(0.99 * (n - 1))], 2)
            first_day_ms = [v for d, v in day_ms if d is not None and d.day == 1]
            other_ms = [v for d, v in day_ms if d is not None and d.day != 1]
            spike_ratio = round((sum(first_day_ms) / len(first_day_ms)) / (sum(other_ms) / len(other_ms)), 2) if (
                first_day_ms and other_ms and sum(other_ms) > 0
            ) else None
            yr_buckets: dict[int, list[float]] = defaultdict(list)
            for d, v in day_ms:
                if d is not None:
                    yr_buckets[d.year].append(v)
            yearly_csv = []
            for yr in sorted(yr_buckets):
                bv = yr_buckets[yr]
                yavg = sum(bv) / len(bv)
                yearly_csv.append({
                    "year": yr,
                    "days": float(len(bv)),
                    "minutes": round(sum(bv) / 60000.0, 2),
                    "avg_ms_per_day": round(yavg, 2),
                    "d_per_min": round(60000.0 / yavg, 2) if yavg > 0 else 0.0,
                })
            return {
                "track": "hoi4_perf_accel_days.csv",
                "samples": n,
                "avg_ms_per_day": round(avg_ms, 2),
                "d_per_min": d_per_min,
                "p50_ms": p50,
                "p95_ms": p95,
                "p99_ms": p99,
                "month_start_spike": {
                    "ratio": spike_ratio,
                    "avg_s": round((sum(first_day_ms) / len(first_day_ms)) / 1000.0, 2) if first_day_ms else None,
                    "max_s": round(max(first_day_ms) / 1000.0, 2) if first_day_ms else None,
                } if first_day_ms else spike_ratio,
                "yearly": yearly_csv,
            }

    mon = parse_monitor_tsv(run_dir / "observe_monitor.tsv")
    if mon.get("overall") and mon["overall"].get("minutes", 0) > 0:
        ov = mon["overall"]
        dpm = ov["d_per_min"]
        return {
            "track": "observe_monitor.tsv",
            "samples": mon.get("samples", 0),
            "avg_ms_per_day": round(60000.0 / dpm, 2) if dpm > 0 else None,
            "d_per_min": dpm,
            "month_start_spike": None,
            "yearly": mon.get("yearly", []),
        }

    # Track 2b fallback: game.log [HH:MM:SS][YYYY.MM.DD.HH]: wall clock minus pauses (dt > 20s)
    if game_log_path is not None and game_log_path.is_file():
        samples: list[tuple[int, dt.date]] = []
        day_offset = 0
        prev_sec: int | None = None
        samples: list[tuple[int, dt.date, int]] = []
        day_offset = 0
        prev_sec: int | None = None
        for ln in game_log_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = _LOG_PREFIX_RE.match(ln)
            if not m:
                continue
            hms = _parse_hms(m.group(1))
            if hms is None:
                continue
            st = strip_log_prefixes(ln)
            if st is None:
                continue
            gdt = _parse_game_datetime_hours(st[0])
            if gdt is None:
                continue
            if prev_sec is not None and hms < prev_sec - 60:
                day_offset += 86400
            prev_sec = hms
            samples.append((day_offset + hms, gdt[0], gdt[1]))
        if len(samples) >= 2:
            active_sec = 0.0
            active_hours = 0.0
            year_sec: dict[int, float] = defaultdict(float)
            year_hours: dict[int, float] = defaultdict(float)
            month_spikes: list[float] = []
            for (t0, d0, h0), (t1, d1, h1) in zip(samples, samples[1:]):
                dt_s = t1 - t0
                dh = (d1 - d0).days * 24 + (h1 - h0)
                if dt_s < 0 or dh < 0:
                    continue
                # Skip real human pauses (>120s or >60s with <=2h progress) while preserving intra-day ticks (dd==0) and 4-55s month-start spikes
                if dt_s > 120 or (dt_s > 60 and dh <= 2):
                    continue
                if dh == 0 and dt_s == 0:
                    continue
                active_sec += dt_s
                active_hours += dh
                year_sec[d0.year] += dt_s
                year_hours[d0.year] += dh
                if d1.day == 1 and h1 <= 2 and dt_s >= 4.0:
                    month_spikes.append(float(dt_s))
            active_days = active_hours / 24.0
            if active_sec > 0 and active_days > 0:
                dpm = round(active_days / (active_sec / 60.0), 2)
                yearly = []
                for yr in sorted(year_sec):
                    ys = year_sec[yr]
                    yd = year_hours[yr] / 24.0
                    if ys > 0 and yd > 0:
                        yearly.append(
                            {
                                "year": yr,
                                "days": round(yd, 2),
                                "minutes": round(ys / 60.0, 2),
                                "avg_ms_per_day": round((ys * 1000.0) / yd, 2),
                                "d_per_min": round(yd / (ys / 60.0), 2),
                            }
                        )
                spike_summary = (
                    {
                        "count_ge4s": len(month_spikes),
                        "avg_s": round(sum(month_spikes) / len(month_spikes), 2),
                        "max_s": round(max(month_spikes), 2),
                    }
                    if month_spikes
                    else None
                )
                return {
                    "track": "game.log(hourly_all_ticks)",
                    "samples": len(samples),
                    "avg_ms_per_day": round((active_sec * 1000.0) / active_days, 2),
                    "d_per_min": dpm,
                    "month_start_spike": spike_summary,
                    "yearly": yearly,
                }

    return {"track": "unavailable", "samples": 0, "avg_ms_per_day": None, "d_per_min": None, "month_start_spike": None, "yearly": []}


def _in_window(iso_date: str, start: str | None, end: str | None) -> bool:
    if not iso_date or len(iso_date) < 10:
        return False
    if start and iso_date < start:
        return False
    if end and iso_date > end:
        return False
    return True


def _load_error_classifier():
    if str(_SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPT_DIR))
    from check_mod import check_error_log_regression
    return check_error_log_regression


def compute_scorecard(run_dir: Path, milestones_path: Path | None = None, profile: str = "default") -> dict:
    """Compute Telemetry 2.0 0-100 scorecard against tools/historical_milestones.json."""
    mpath = milestones_path or _DEFAULT_MILESTONES_PATH
    spec = json.loads(mpath.read_text(encoding="utf-8"))
    rt_err_path, _ = _pick_primary_log(run_dir, "error.log")
    rt_err = parse_error_log(rt_err_path)
    game_log_path, _ = _pick_primary_log(run_dir, "game.log")
    glog = parse_game_log(game_log_path)
    speed = parse_dual_track_speed(run_dir, game_log_path)

    classify_err = _load_error_classifier()
    err_cls = classify_err(rt_err_path) if rt_err_path is not None else {
        "present": False,
        "total_lines": 0,
        "counts": {"external_env": 0, "engine_cmd_drop": 0, "engine_ai_invalid": 0, "mod_script_error": 0, "other_engine": 0},
        "mod_script_errors": [],
        "ok": True,
    }

    last_iso = glog.get("last_date") or ""
    wars = glog.get("wars", [])
    caps = glog.get("capitulations", [])
    annual = glog.get("annual", [])
    se_cnt = len(glog.get("super_events", []))
    total_ai_cmd = sum(rt_err.get("ai_commands", {}).values())
    v302_markers = glog.get("v302_markers", Counter())
    yearly_by_yr = {int(r["year"]): r for r in speed.get("yearly", []) if "year" in r}

    cap_by_loser: dict[str, list[dict]] = defaultdict(list)
    for c in caps:
        cap_by_loser[c.get("loser", "")].append(c)

    annual_years_by_tag: dict[str, set[int]] = defaultdict(set)
    for a in annual:
        try:
            annual_years_by_tag[a.get("tag", "")].add(int(a.get("year", 0)))
        except (TypeError, ValueError):
            pass

    if profile and profile != "default" and isinstance(spec.get("profiles"), dict) and profile in spec["profiles"]:
        ms_list = spec["profiles"][profile]
    else:
        ms_list = spec.get("milestones", [])

    results: list[dict] = []
    total_earned = 0
    total_possible = 0
    for ms in ms_list:
        pts_max = int(ms["points"])
        total_possible += pts_max
        mtype = ms["type"]
        earned = 0
        status = "FAIL"
        detail = ""

        if mtype == "mod_script_error_max":
            cnt = err_cls["counts"]["mod_script_error"]
            if not err_cls["present"]:
                status = "NOT_REACHED"
                detail = "no runtime error.log"
            elif cnt <= int(ms.get("max_count", 0)):
                earned = pts_max
                status = "PASS"
                detail = f"mod_script_error={cnt}"
            else:
                detail = f"mod_script_error={cnt} (limit {ms.get('max_count', 0)})"
        elif mtype == "min_end_date":
            tgt = ms["target_date"]
            if last_iso and last_iso >= tgt:
                earned = pts_max
                status = "PASS"
                detail = f"last_date={last_iso} >= {tgt}"
            else:
                detail = f"last_date={last_iso or 'none'} < {tgt}"
        elif mtype == "runtime_error_max":
            rt_cnt = int(rt_err.get("runtime_lines", 0))
            if not rt_err.get("present"):
                status = "NOT_REACHED"
                detail = "no runtime error.log"
            elif rt_cnt < int(ms["max_count"]):
                earned = pts_max
                status = "PASS"
                detail = f"runtime_lines={rt_cnt} < {ms['max_count']}"
            elif "partial_max" in ms and rt_cnt < int(ms["partial_max"]):
                earned = int(ms.get("partial_points", 0))
                status = "PARTIAL"
                detail = f"runtime_lines={rt_cnt} < {ms['partial_max']}"
            else:
                detail = f"runtime_lines={rt_cnt}"
        elif mtype == "ai_cmd_max":
            if not rt_err.get("present"):
                status = "NOT_REACHED"
                detail = "no runtime error.log"
            elif total_ai_cmd < int(ms["max_count"]):
                earned = pts_max
                status = "PASS"
                detail = f"ai_commands={total_ai_cmd} < {ms['max_count']}"
            elif "partial_max" in ms and total_ai_cmd < int(ms["partial_max"]):
                earned = int(ms.get("partial_points", 0))
                status = "PARTIAL"
                detail = f"ai_commands={total_ai_cmd} < {ms['partial_max']}"
            else:
                detail = f"ai_commands={total_ai_cmd}"
        elif mtype == "war_pair":
            hits = [
                w["iso_date"]
                for w in wars
                if w["initiator"] == ms["initiator"]
                and w["target"] == ms["target"]
                and _in_window(w["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            if hits:
                earned = pts_max
                status = "PASS"
                detail = hits[0]
            else:
                detail = f"no {ms['initiator']}->{ms['target']} war in window"
        elif mtype == "survival_past":
            tag = ms["tag"]
            min_date = ms["min_date"]
            min_yr = int(min_date[:4])
            early_caps = [c["iso_date"] for c in cap_by_loser.get(tag, []) if c["iso_date"] < min_date]
            if last_iso and last_iso < min_date and not early_caps:
                status = "NOT_REACHED"
                detail = f"run ended {last_iso} before {min_date}"
            elif not early_caps and (any(y >= min_yr for y in annual_years_by_tag.get(tag, set())) or last_iso >= min_date):
                earned = pts_max
                status = "PASS"
                detail = f"{tag} intact >= {min_date}"
            else:
                detail = f"{tag} capitulated {early_caps[0]}" if early_caps else f"{tag} missing >= {min_date}"
        elif mtype == "capitulation":
            loser = ms["loser"]
            winner = ms.get("winner")
            hits = [
                c["iso_date"]
                for c in cap_by_loser.get(loser, [])
                if (winner is None or c["winner"] == winner)
                and _in_window(c["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            if hits:
                earned = pts_max
                status = "PASS"
                detail = hits[0]
            else:
                detail = f"{loser} did not cap in window"
        elif mtype == "capitulation_any":
            losers = set(ms.get("losers", []))
            hits = [
                f"{c['loser']}({c['iso_date']})"
                for c in caps
                if c["loser"] in losers and _in_window(c["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            if hits:
                earned = pts_max
                status = "PASS"
                detail = hits[0]
            else:
                detail = "none capitulated in window"
        elif mtype == "war_or_cap":
            inits = set(ms.get("alt_initiators") or [ms["initiator"]])
            whits = [
                w["iso_date"]
                for w in wars
                if w["initiator"] in inits
                and w["target"] == ms["target"]
                and _in_window(w["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            chits = [
                c["iso_date"]
                for c in cap_by_loser.get(ms["target"], [])
                if _in_window(c["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            unannexed_after = ms.get("pass_if_target_unannexed_after")
            if whits or chits:
                earned = pts_max
                status = "PASS"
                detail = whits[0] if whits else chits[0]
            elif unannexed_after and last_iso and last_iso >= str(unannexed_after) and not cap_by_loser.get(ms["target"]):
                earned = pts_max
                status = "PASS"
                detail = f"{ms['target']} remained independent through {unannexed_after}"
            else:
                detail = f"missing {ms['initiator']}/{ms['target']}"
        elif mtype == "war_count":
            targets = set(ms.get("targets", []))
            hit_tags = sorted(
                {
                    w["target"]
                    for w in wars
                    if w["initiator"] == ms["initiator"]
                    and w["target"] in targets
                    and _in_window(w["iso_date"], ms.get("window_start"), ms.get("window_end"))
                }
            )
            if len(hit_tags) >= int(ms["min_hits"]):
                earned = pts_max
                status = "PASS"
                detail = ",".join(hit_tags)
            else:
                detail = f"hits={hit_tags} (<{ms['min_hits']})"
        elif mtype == "war_pair_any_target":
            targets = set(ms.get("targets", []))
            hits = [
                f"{w['target']}({w['iso_date']})"
                for w in wars
                if w["initiator"] == ms["initiator"]
                and w["target"] in targets
                and _in_window(w["iso_date"], ms.get("window_start"), ms.get("window_end"))
            ]
            if hits:
                earned = pts_max
                status = "PASS"
                detail = hits[0]
            else:
                detail = f"no {ms['initiator']} Pacific war"
        elif mtype == "super_events_min":
            mc = int(ms["min_count"])
            if se_cnt >= mc:
                earned = pts_max
                status = "PASS"
            detail = f"SE={se_cnt} (min {mc})"
        elif mtype == "tick_speed":
            dpm = speed.get("d_per_min")
            if dpm is None:
                status = "NOT_REACHED"
                detail = "no speed samples"
            elif dpm >= float(ms["target_d_per_min"]):
                earned = pts_max
                status = "PASS"
                detail = f"{dpm:.2f} d/min ({speed['track']})"
            elif "partial_d_per_min" in ms and dpm >= float(ms["partial_d_per_min"]):
                earned = int(ms.get("partial_points", 0))
                status = "PARTIAL"
                detail = f"{dpm:.2f} d/min ({speed['track']})"
            else:
                detail = f"{dpm:.2f} d/min < {ms.get('partial_d_per_min', ms['target_d_per_min'])}"
        elif mtype == "marker_count_min":
            prefixes = ms.get("prefixes") or ([ms["prefix"]] if "prefix" in ms else [])
            mc = int(ms.get("min_count", 1))
            hits_cnt = sum(int(v302_markers.get(p, 0)) for p in prefixes)
            if hits_cnt >= mc:
                earned = pts_max
                status = "PASS"
            elif last_iso and ms.get("window_end") and last_iso < str(ms["window_end"]):
                status = "NOT_REACHED"
            detail = f"{'+'.join(prefixes)}={hits_cnt} (min {mc})"
        elif mtype == "yearly_speed_max_ms":
            yr_checks = ms.get("years", [])
            sub_earned = 0
            parts = []
            reached_any = False
            for yc in yr_checks:
                yr = int(yc["year"])
                max_ms = float(yc["max_ms_per_day"])
                sub_pts = int(yc["points"])
                row = yearly_by_yr.get(yr)
                if row and row.get("avg_ms_per_day") is not None:
                    reached_any = True
                    actual_ms = float(row["avg_ms_per_day"])
                    if actual_ms <= max_ms:
                        sub_earned += sub_pts
                        parts.append(f"{yr}:{actual_ms:.0f}ms OK")
                    else:
                        parts.append(f"{yr}:{actual_ms:.0f}ms>{max_ms:.0f}")
                else:
                    parts.append(f"{yr}:N/A")
            earned = min(pts_max, sub_earned)
            if not reached_any:
                status = "NOT_REACHED"
            elif earned >= pts_max:
                status = "PASS"
            elif earned > 0:
                status = "PARTIAL"
            detail = ", ".join(parts)
        elif mtype == "era_speed_floor":
            yr_checks = ms.get("eras", [])
            sub_earned = 0
            parts = []
            reached_any = False
            for ec in yr_checks:
                yr = int(ec["year"])
                min_dpm = float(ec["min_d_per_min"])
                sub_pts = int(ec["points"])
                row = yearly_by_yr.get(yr)
                if row and row.get("d_per_min") is not None:
                    reached_any = True
                    actual_dpm = float(row["d_per_min"])
                    if actual_dpm >= min_dpm:
                        sub_earned += sub_pts
                        parts.append(f"{yr}:{actual_dpm:.1f}d/m OK")
                    else:
                        parts.append(f"{yr}:{actual_dpm:.1f}<{min_dpm:.1f}")
                else:
                    parts.append(f"{yr}:N/A")
            earned = min(pts_max, sub_earned)
            status = "NOT_REACHED" if not reached_any else ("PASS" if earned >= pts_max else ("PARTIAL" if earned > 0 else "FAIL"))
            detail = ", ".join(parts)
        elif mtype == "month_spike_max_s":
            max_allowed = float(ms.get("max_s", 5.0))
            sp_info = speed.get("month_start_spike")
            if isinstance(sp_info, dict) and sp_info.get("max_s") is not None:
                actual_max = float(sp_info["max_s"])
                if actual_max <= max_allowed:
                    earned = pts_max
                    status = "PASS"
                detail = f"month_spike_max={actual_max:.2f}s (limit {max_allowed:.2f}s)"
            else:
                status = "NOT_REACHED"
                detail = "no month-start spike telemetry"
        elif mtype == "demob_cap_compliance":
            snaps = glog.get("perf_snaps", [])
            min_yr = int(ms.get("min_year", 1950))
            max_divs = int(ms.get("max_global_divs", 2500))
            rel_snaps = [s for s in snaps if str(s.get("year", "")).isdigit() and int(s["year"]) >= min_yr]
            if not rel_snaps:
                status = "NOT_REACHED"
                detail = f"no DHGE_PERF_SNAP >= {min_yr}"
            else:
                peak_divs = max(int(float(s.get("divs", 0))) for s in rel_snaps)
                if peak_divs <= max_divs:
                    earned = pts_max
                    status = "PASS"
                detail = f"peak_global_divs={peak_divs} (limit {max_divs}, snaps={len(rel_snaps)})"
        elif mtype == "butterfly_divergence_check":
            expected = ms.get("preset")
            presets = glog.get("butterfly_presets", [])
            if expected:
                if expected in presets:
                    earned = pts_max
                    status = "PASS"
                detail = f"presets={presets} (expected {expected})"
            else:
                if presets or v302_markers.get("DHGE_BUTTERFLY_ACTIVE", 0) > 0:
                    earned = pts_max
                    status = "PASS"
                detail = f"butterfly_hits={v302_markers.get('DHGE_BUTTERFLY_ACTIVE', 0)}"
        elif mtype == "mp_oos_static_and_log_audit":
            oos_hits = list(glog.get("oos_lines", []))
            oos_dir = run_dir / "oos"
            if oos_dir.is_dir():
                oos_hits.extend(p.name for p in sorted(oos_dir.glob("*")) if p.is_file())
            if not oos_hits:
                earned = pts_max
                status = "PASS"
                detail = "0 OOS events detected"
            else:
                detail = f"{len(oos_hits)} OOS hits: {oos_hits[:3]}"

        # Consistent NOT_REACHED verdict for unmet windowed milestones when run stopped before window_end
        if (
            status == "FAIL"
            and last_iso
            and mtype in ("war_pair", "capitulation", "capitulation_any", "war_or_cap", "war_count", "war_pair_any_target")
            and ms.get("window_end")
            and last_iso < str(ms["window_end"])
        ):
            status = "NOT_REACHED"
            detail = f"run ended {last_iso} before {ms['window_end']} ({detail})"

        total_earned += earned
        results.append(
            {
                "id": ms["id"],
                "priority": ms["priority"],
                "title": ms["title"],
                "status": status,
                "earned": earned,
                "points": pts_max,
                "detail": detail,
            }
        )

    pct = (total_earned / total_possible * 100.0) if total_possible > 0 else 0.0
    grade = "A" if pct >= 90 else ("B" if pct >= 80 else ("C" if pct >= 70 else ("D" if pct >= 60 else "F")))
    return {
        "run_dir": str(run_dir),
        "score": total_earned,
        "max_score": total_possible,
        "grade": grade,
        "date_span": {"first": glog.get("first_date"), "last": last_iso or None},
        "dual_track_speed": speed,
        "error_buckets": err_cls["counts"],
        "mod_script_errors_sample": err_cls["mod_script_errors"][:10],
        "counts": {
            "wars": len(wars),
            "capitulations": len(caps),
            "super_events": se_cnt,
            "axis_puppets": len(glog.get("puppets", [])),
            "collabs": len(glog.get("collabs", [])),
            "annual_rows": len(annual),
            "fuel_rows": len(glog.get("fuel", [])),
            "money_rows": len(glog.get("money", [])),
        },
        "milestones": results,
    }


def render_scorecard_markdown(sc: dict) -> str:
    """Render compute_scorecard() dict into a concise P0-P2 Markdown scorecard."""
    sp = sc["dual_track_speed"]
    eb = sc["error_buckets"]
    cnt = sc["counts"]
    out: list[str] = [
        f"# Telemetry 2.0 Scorecard — `{Path(sc['run_dir']).name}`",
        "",
        f"- **Score**: **`{sc['score']} / {sc['max_score']}`** (Grade **{sc['grade']}**)",
        f"- **Span**: `{sc['date_span'].get('first') or '?'}` -> `{sc['date_span'].get('last') or '?'}`",
        f"- **Speed (`{sp['track']}`)**: `d/min={sp['d_per_min']}`, `ms/day={sp['avg_ms_per_day']}`"
        + (f", `month_start_spike={sp['month_start_spike']}x`" if sp.get("month_start_spike") is not None else ""),
        f"- **Counters**: wars={cnt['wars']}, caps={cnt['capitulations']}, SE={cnt['super_events']}, "
        f"puppets={cnt['axis_puppets']}, collabs={cnt['collabs']}, fuel_rows={cnt['fuel_rows']}",
        "",
        "## Error Buckets",
        "| Bucket | Count |",
        "|---|---:|",
    ]
    for k in ("mod_script_error", "engine_ai_invalid", "engine_cmd_drop", "external_env", "other_engine"):
        out.append(f"| `{k}` | {eb.get(k, 0)} |")
    out.extend(
        [
            "",
            "## Historical & Stability Milestones (P0-P2)",
            "| Priority | Milestone | Status | Score | Detail |",
            "|---|---|---|---:|---|",
        ]
    )
    for m in sc["milestones"]:
        out.append(
            f"| {m['priority']} | {m['title']} | **{m['status']}** | {m['earned']}/{m['points']} | `{_md_escape(str(m['detail']))}` |"
        )
    out.append("")
    return "\n".join(out)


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


def compare_runs_markdown(current_dir: Path, baseline_dir: Path, profile: str = "default", milestones_path: Path | None = None) -> str:
    """Telemetry 3.0 regression diff comparing current run against a baseline run directory (>8% slowdown flagged)."""
    cur = compute_scorecard(current_dir, milestones_path=milestones_path, profile=profile)
    base = compute_scorecard(baseline_dir, milestones_path=milestones_path, profile=profile)
    cur_yr = {int(r["year"]): r for r in cur["dual_track_speed"].get("yearly", []) if "year" in r}
    base_yr = {int(r["year"]): r for r in base["dual_track_speed"].get("yearly", []) if "year" in r}
    all_yrs = sorted(set(cur_yr) | set(base_yr))

    out: list[str] = [
        f"# Telemetry 3.0 Regression Compare: `{current_dir.name}` vs `{baseline_dir.name}`",
        "",
        f"- **Profile**: `{profile}`",
        f"- **Score**: `{base['score']}/{base['max_score']} ({base['grade']})` -> **`{cur['score']}/{cur['max_score']} ({cur['grade']})`** (`{cur['score'] - base['score']:+d}`)",
        f"- **Mod Script Errors**: `{base['error_buckets'].get('mod_script_error', 0)}` -> **`{cur['error_buckets'].get('mod_script_error', 0)}`**",
        f"- **AI Invalid/Dropped**: `{base['error_buckets'].get('engine_ai_invalid', 0) + base['error_buckets'].get('engine_cmd_drop', 0)}` -> **`{cur['error_buckets'].get('engine_ai_invalid', 0) + cur['error_buckets'].get('engine_cmd_drop', 0)}`**",
        "",
        "## Yearly Speed Regression Table (`> +8%` ms/day triggers REGRESSION flag)",
        "",
        "| Year | Baseline ms/d | Current ms/d | Delta % | Verdict |",
        "|---:|---:|---:|---:|---|",
    ]
    regressions = 0
    for yr in all_yrs:
        b = base_yr.get(yr, {}).get("avg_ms_per_day")
        c = cur_yr.get(yr, {}).get("avg_ms_per_day")
        if b and c and b > 0:
            delta_pct = (c - b) / b * 100.0
            verdict = "REGRESSION (>+8%)" if delta_pct > 8.0 else ("IMPROVED" if delta_pct < -5.0 else "OK")
            if delta_pct > 8.0:
                regressions += 1
            out.append(f"| {yr} | {b:.1f} | {c:.1f} | {delta_pct:+.1f}% | {verdict} |")
        else:
            out.append(f"| {yr} | {b if b is not None else '-'} | {c if c is not None else '-'} | - | N/A |")
    out.append("")
    out.append(f"**Overall Regression Gate**: `{'FAIL (' + str(regressions) + ' yearly regressions > 8%)' if regressions else 'PASS (0 regressions > 8%)'}`")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize a live HOI4 observer run directory or compute Telemetry 3.0 scorecard.")
    parser.add_argument("run_dir", type=Path, help="Path to observer run directory (e.g. tests/runs/v500_live)")
    parser.add_argument("--top", type=int, default=15, help="Max top error/command rows to print (default: 15)")
    parser.add_argument("--output", type=Path, default=None, help="Optional file path to write output")
    parser.add_argument("--scorecard", action="store_true", help="Compute 0-100 P0-P2 historical & stability scorecard")
    parser.add_argument("--milestones", type=Path, default=None, help="Override path to historical_milestones.json")
    parser.add_argument("--profile", type=str, default="default", help="Scorecard milestone profile (default | act2_coldwar_1945_1968 | 2acw | tripolar)")
    parser.add_argument("--compare", type=Path, default=None, help="Baseline run directory for Telemetry 3.0 regression diff")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    args = parser.parse_args(argv)

    if not args.run_dir.is_dir():
        print(f"[ERROR] Run directory not found: {args.run_dir}", file=sys.stderr)
        return 1

    if args.compare is not None:
        if not args.compare.is_dir():
            print(f"[ERROR] Baseline run directory not found: {args.compare}", file=sys.stderr)
            return 1
        rendered = compare_runs_markdown(args.run_dir, args.compare, profile=args.profile, milestones_path=args.milestones)
    elif args.scorecard:
        sc = compute_scorecard(args.run_dir, milestones_path=args.milestones, profile=args.profile)
        rendered = json.dumps(sc, indent=2, ensure_ascii=False) if args.as_json else render_scorecard_markdown(sc)
    else:
        if args.as_json:
            sc = compute_scorecard(args.run_dir, milestones_path=args.milestones, profile=args.profile)
            rendered = json.dumps(sc, indent=2, ensure_ascii=False)
        else:
            rendered = render_markdown(args.run_dir, top_n=max(1, args.top))

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"[OK] Wrote telemetry output to {args.output} ({len(rendered)} chars)")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
