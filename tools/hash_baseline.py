"""Record and verify SHA-256 baseline hashes of key Darkest Hour & DH CN files."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_DH_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\3607150697")
DEFAULT_DH_CN_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\2844183697")

KEY_DH_FILES = [
    "descriptor.mod",
    "common/defines/01_DH.lua",
    "common/buildings/00_buildings.txt",
    "common/national_focus/GER_focus.txt",
    "common/ai_strategy_plans/GER.txt",
    "common/ai_strategy/GER.txt",
    "common/characters/GER.txt",
    "common/decisions/GER_decisions.txt",
    "common/decisions/_Occupation_GER_decisions.txt",
    "common/decisions/GER_Balkan_decisions.txt",
    "common/ideas/GER.txt",
    "common/ideas/GER_STR.txt",
    "common/dynamic_modifiers/DH_GER_dynamic_modifiers.txt",
    "common/scripted_effects/GER_scripted_effects.txt",
    "common/scripted_effects/GER_SS_scripted_effects.txt",
    "common/scripted_triggers/GER_scripted_triggers.txt",
    "common/scripted_triggers/GER_SS_scripted_triggers.txt",
    "common/on_actions/DH_AI_Templates_on_actions.txt",
    "common/on_actions/DH_on_weekly.txt",
    "common/on_actions/DH_on_monthly.txt",
    "common/scripted_guis/_Topbar_scripted_gui.txt",
    "common/scripted_guis/_Construction_Speed_scripted_gui.txt",
    "events/GER_events.txt",
    "events/Defeat_of_Germany_events.txt",
    "events/GER_SOV_War_events.txt",
    "events/GER_SS_events.txt",
    "events/GER_Victory_in_the_East_events.txt",
    "events/GER_Victory_in_the_West_events.txt",
    "history/countries/GER - Germany.txt",
    "interface/_Goals.gfx",
]

KEY_DH_CN_FILES = [
    "descriptor.mod",
    "interface/_Fonts.gfx",
]


def hash_file(path: Path) -> dict:
    data = path.read_bytes()
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def collect_hashes(dh_dir: Path, dh_cn_dir: Path | None, extra_dh_files: list[str] | None = None) -> dict:
    dh_files = list(extra_dh_files) if extra_dh_files is not None else list(KEY_DH_FILES)
    dh_records: dict[str, dict] = {}
    missing: list[str] = []

    for rel in dh_files:
        fp = dh_dir / Path(rel)
        if not fp.is_file():
            missing.append(f"DH/{rel}")
            continue
        dh_records[rel] = hash_file(fp)

    dh_cn_records: dict[str, dict] = {}
    if dh_cn_dir is not None and dh_cn_dir.is_dir():
        for rel in KEY_DH_CN_FILES:
            fp = dh_cn_dir / Path(rel)
            if not fp.is_file():
                missing.append(f"DH_CN/{rel}")
                continue
            dh_cn_records[rel] = hash_file(fp)

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dh_dir": str(dh_dir),
        "dh_cn_dir": str(dh_cn_dir) if dh_cn_dir else None,
        "dh_files": dh_records,
        "dh_cn_files": dh_cn_records,
        "missing": missing,
    }


def compare_baselines(expected: dict, current: dict) -> dict:
    changes: list[dict] = []
    for section in ("dh_files", "dh_cn_files"):
        exp_map = expected.get(section, {})
        cur_map = current.get(section, {})
        all_keys = sorted(set(exp_map) | set(cur_map))
        for key in all_keys:
            if key not in cur_map:
                changes.append({"section": section, "file": key, "status": "missing"})
            elif key not in exp_map:
                changes.append({"section": section, "file": key, "status": "added", "new_sha256": cur_map[key]["sha256"]})
            elif exp_map[key]["sha256"] != cur_map[key]["sha256"]:
                changes.append(
                    {
                        "section": section,
                        "file": key,
                        "status": "modified",
                        "old_sha256": exp_map[key]["sha256"],
                        "new_sha256": cur_map[key]["sha256"],
                    }
                )
    return {
        "ok": len(changes) == 0 and len(current.get("missing", [])) == 0,
        "checked_dh_files": len(current.get("dh_files", {})),
        "checked_dh_cn_files": len(current.get("dh_cn_files", {})),
        "changes": changes,
        "missing": current.get("missing", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Write or verify DH baseline SHA-256 hashes.")
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--dh-cn-dir", type=Path, default=DEFAULT_DH_CN_DIR)
    parser.add_argument("--baseline", type=Path, default=PROJECT_ROOT / "baseline" / "dh_hashes.json")
    parser.add_argument("--verify", action="store_true", help="Compare current files against existing baseline.")
    args = parser.parse_args()

    current = collect_hashes(args.dh_dir, args.dh_cn_dir)
    if args.verify:
        if not args.baseline.is_file():
            print(f"[ERROR] Baseline file not found: {args.baseline}", file=sys.stderr)
            return 2
        expected = json.loads(args.baseline.read_text(encoding="utf-8"))
        diff = compare_baselines(expected, current)
        if not diff["ok"]:
            print(f"[DRIFT] Detected {len(diff['changes'])} change(s), {len(diff['missing'])} missing:", file=sys.stderr)
            for ch in diff["changes"]:
                print(f"  - [{ch['status']}] {ch['section']}:{ch['file']}", file=sys.stderr)
            for m in diff["missing"]:
                print(f"  - [missing] {m}", file=sys.stderr)
            return 1
        print(
            f"[OK] Baseline verified: {diff['checked_dh_files']} DH files, "
            f"{diff['checked_dh_cn_files']} DH CN files unchanged."
        )
        return 0

    if current["missing"]:
        print(f"[WARN] Missing files: {current['missing']}", file=sys.stderr)
    args.baseline.parent.mkdir(parents=True, exist_ok=True)
    args.baseline.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[OK] Wrote {args.baseline} "
        f"(DH={len(current['dh_files'])}, DH_CN={len(current['dh_cn_files'])}, missing={len(current['missing'])})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
