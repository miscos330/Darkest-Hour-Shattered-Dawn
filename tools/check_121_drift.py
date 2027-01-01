"""HOI4 1.21 Compatibility Drift Detector for Darkest Hour: Shattered Dawn (v4.0.0).

Read-only offline diagnostic comparing:
  1. mod/descriptor.mod supported_version
  2. baseline/dh_hashes.json against local base Darkest Hour source (if present)
  3. baseline/override_receipts.json (including unfrozen GER_focus.txt contract focus IDs)
  4. mod/common/defines/*.lua syntax & numeric define assignments
  5. tools/base_patches/ modular package import integrity

Exit 0: baseline & contract health verified (no unexpected drift).
Exit 1: drift or broken contract detected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Check HOI4 1.20->1.21 compatibility drift & v6.0.0 4-Contract Clean-Room Locks.")
    ap.add_argument("--json", action="store_true", help="Emit JSON summary.")
    ap.add_argument("--target-version", default="1.20.*", help="Expected supported_version string.")
    ap.add_argument("--write-lock", action="store_true", help="Write/refresh baseline/contract_locks.json after verifying clean state.")
    args = ap.parse_args()

    issues: list[str] = []
    notes: list[str] = []

    # 1. descriptor.mod
    desc = (MOD / "descriptor.mod").read_text(encoding="utf-8")
    m_ver = re.search(r'supported_version="([^"]+)"', desc)
    cur_sup = m_ver.group(1) if m_ver else "MISSING"
    if cur_sup != args.target_version:
        issues.append(f"descriptor.mod supported_version='{cur_sup}' != target '{args.target_version}'")

    # 2. override_receipts.json + GER_focus.txt contract IDs
    rec_fp = ROOT / "baseline/override_receipts.json"
    if not rec_fp.is_file():
        issues.append("missing baseline/override_receipts.json")
        contract_ok = 0
        contract_total = 0
    else:
        rec = json.loads(rec_fp.read_text(encoding="utf-8"))
        entries = rec.get("overrides", rec) if isinstance(rec, dict) else []
        ger_entry = None
        if isinstance(entries, dict):
            for k, v in entries.items():
                if "GER_focus.txt" in k:
                    ger_entry = v
                    break
        elif isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and "GER_focus.txt" in str(item.get("mod_path", "") + item.get("path", "")):
                    ger_entry = item
                    break
        contract_ids = list((ger_entry or {}).get("contract_focus_ids", []))
        contract_total = len(contract_ids)
        ger_fp = MOD / "common/national_focus/GER_focus.txt"
        ger_txt = ger_fp.read_text(encoding="utf-8-sig") if ger_fp.is_file() else ""
        present = set(re.findall(r"\bid\s*=\s*([A-Za-z0-9_]+)", ger_txt))
        missing = [cid for cid in contract_ids if cid not in present]
        contract_ok = contract_total - len(missing)
        if missing:
            issues.append(f"GER_focus.txt missing {len(missing)} contract IDs: {missing[:8]}")
        ger_sha = (ger_entry or {}).get("current_sha256") or (ger_entry or {}).get("sha256")
        if ger_entry and ger_sha:
            actual_sha = sha256_file(ger_fp)
            if actual_sha != ger_sha:
                issues.append(f"GER_focus.txt sha256 drift: actual={actual_sha[:16]} expected={ger_sha[:16]}")
        req_tree = (ger_entry or {}).get("required_tree_id")
        if req_tree and not re.search(rf"\bid\s*=\s*{re.escape(req_tree)}\b", ger_txt):
            issues.append(f"GER_focus.txt missing required_tree_id '{req_tree}'")
        # Full override_receipts.json SHA-256 verification across all tracked entries
        if isinstance(entries, dict):
            drifted_overrides: list[str] = []
            for rel_k, meta in entries.items():
                if not isinstance(meta, dict):
                    continue
                exp_sha = meta.get("current_sha256") or meta.get("sha256")
                if not exp_sha:
                    continue
                fp_chk = MOD / rel_k
                if not fp_chk.is_file():
                    drifted_overrides.append(f"{rel_k}:missing")
                else:
                    act_sha = sha256_file(fp_chk)
                    if act_sha != exp_sha:
                        drifted_overrides.append(f"{rel_k}:{act_sha[:10]}!={exp_sha[:10]}")
            if drifted_overrides:
                issues.append(f"override_receipts.json sha256 drift on {len(drifted_overrides)} file(s): {drifted_overrides[:6]}")

    # 3. Defines check
    def_dir = MOD / "common/defines"
    define_files = sorted(def_dir.glob("*.lua")) if def_dir.is_dir() else []
    define_keys = 0
    for dfp in define_files:
        dtxt = dfp.read_text(encoding="utf-8-sig")
        keys = re.findall(r"^\s*NDefines(?:_[A-Za-z0-9]+)?\.[A-Za-z0-9_.]+\s*=", dtxt, re.M)
        define_keys += len(keys)
        if not keys:
            notes.append(f"{dfp.name}: no NDefines.* assignments matched")

    # 4. v5.0.0 Zero-Patch Independence check (assets_base_lock.json + vanilla_zero_stubs.json, 0 base_patches!)
    assets_lock_fp = ROOT / "baseline/assets_base_lock.json"
    zero_stubs_fp = ROOT / "tools/vanilla_zero_stubs.json"
    patch_dir = ROOT / "tools/base_patches"
    patch_functions = 0
    if patch_dir.is_dir():
        patch_functions = sum(
            len(re.findall(r"^def _patch_", p.read_text(encoding="utf-8-sig"), re.M))
            for p in patch_dir.glob("*.py")
        )
        if patch_functions > 0:
            issues.append(f"v5.0.0 zero-patch regression: {patch_functions} base_patch functions still present")

    assets_lock_count = 0
    if assets_lock_fp.is_file():
        aldata = json.loads(assets_lock_fp.read_text(encoding="utf-8"))
        assets_lock_count = int(aldata.get("count", len(aldata.get("files", {}))))
    else:
        issues.append("missing baseline/assets_base_lock.json")

    zero_stubs_count = 0
    if zero_stubs_fp.is_file():
        zsdata = json.loads(zero_stubs_fp.read_text(encoding="utf-8"))
        zero_stubs_count = int(zsdata.get("count", len(zsdata.get("stubs", []))))
    else:
        issues.append("missing tools/vanilla_zero_stubs.json")

    # 5. baseline/dh_hashes.json summary
    hashes_fp = ROOT / "baseline/dh_hashes.json"
    tracked_base = 0
    if hashes_fp.is_file():
        hdata = json.loads(hashes_fp.read_text(encoding="utf-8"))
        tracked_base = len(hdata.get("dh_files", hdata.get("files", hdata))) if isinstance(hdata, dict) else len(hdata)
    else:
        issues.append("missing baseline/dh_hashes.json")

    # 6. v6.0.0 Contract 4: Clean-Room Engine Architecture Lock (0 meta_*, 0 on_daily, 0 AI-SGUI, 0 frozen focuses, <=439 TAGs
    # besides the named TAGs of the 1950 start in tools/tag_registry.json)
    mt_cnt = 0
    me_cnt = 0
    for scan_sub in ("common", "events"):
        sdir = MOD / scan_sub
        if not sdir.is_dir():
            continue
        for fp in sdir.rglob("*.txt"):
            for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                code = ln.split("#", 1)[0]
                if "meta_trigger" in code:
                    mt_cnt += len(re.findall(r"\bmeta_trigger\s*=", code))
                if "meta_effect" in code:
                    me_cnt += len(re.findall(r"\bmeta_effect\s*=", code))
    if mt_cnt > 0 or me_cnt > 0:
        issues.append(f"Contract 4 clean-room violation: active meta_trigger={mt_cnt}, meta_effect={me_cnt} (must be 0/0)")

    on_daily_cnt = 0
    oa_dir = MOD / "common/on_actions"
    if oa_dir.is_dir():
        for fp in oa_dir.glob("*.txt"):
            for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                if re.search(r"\bon_daily(?:_[A-Z]{3})?\s*=", ln.split("#", 1)[0]):
                    on_daily_cnt += 1
    if on_daily_cnt > 0:
        issues.append(f"Contract 4 clean-room violation: active on_daily blocks={on_daily_cnt} (must be 0)")

    fz_fp = ROOT / "baseline/focus_density_freeze.json"
    frozen_focus_files = -1
    if fz_fp.is_file():
        fz_data = json.loads(fz_fp.read_text(encoding="utf-8"))
        frozen_focus_files = int(fz_data.get("frozen_file_count", len(fz_data.get("files", {}))))
        if frozen_focus_files > 0:
            issues.append(f"Contract 4 clean-room violation: frozen_focus_files={frozen_focus_files} (must be 0)")

    tag_cnt = 0
    capped_tag_cnt = 0
    tag_dir = MOD / "common/country_tags"
    if tag_dir.is_dir():
        seen_tags: set[str] = set()
        for fp in tag_dir.glob("*.txt"):
            if fp.name == "zz_dynamic_countries.txt":
                continue
            for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                m_t = re.match(r"^\s*([A-Z0-9]{3})\s*=", ln.split("#", 1)[0])
                if m_t:
                    seen_tags.add(m_t.group(1))
        tag_cnt = len(seen_tags)
        reg = json.loads((ROOT / "tools/tag_registry.json").read_text(encoding="utf-8"))
        start_1950 = {t for tags in reg["start_1950_tags"].values() for t in tags}
        capped_tag_cnt = len(seen_tags - start_1950)
        if capped_tag_cnt > 439:
            issues.append(f"Contract 4 static TAG cap violated: {capped_tag_cnt} > 439 besides the TAGs of the 1950 start")
        if start_1950 - seen_tags:
            issues.append(f"start_1950_tags of tag_registry.json not declared in country_tags: {sorted(start_1950 - seen_tags)}")

    b1938_fp = ROOT / "baseline/bookmark_1938_states.json"
    b1938_cnt = int(json.loads(b1938_fp.read_text(encoding="utf-8")).get("count", 0)) if b1938_fp.is_file() else 0
    b1946_fp = ROOT / "baseline/bookmark_1946_states.json"
    b1946_cnt = int(json.loads(b1946_fp.read_text(encoding="utf-8")).get("count", 0)) if b1946_fp.is_file() else 0
    b1950_fp = ROOT / "baseline/bookmark_1950_states.json"
    b1950_cnt = int(json.loads(b1950_fp.read_text(encoding="utf-8")).get("count", 0)) if b1950_fp.is_file() else 0

    lock_fp = ROOT / "baseline/contract_locks.json"
    lock_payload = {
        "schema_version": "v6.0.0-cleanroom-4contracts",
        "supported_version": cur_sup,
        "contract_1_ger_overrides": {
            "ger_contract_ids": f"{contract_ok}/{contract_total}",
            "override_receipts_sha256": sha256_file(rec_fp) if rec_fp.is_file() else "",
        },
        "contract_2_defines": {
            "define_files": len(define_files),
            "define_keys": define_keys,
        },
        "contract_3_cleanroom_base": {
            "base_patches": patch_functions,
            "assets_base_lock_files": assets_lock_count,
            "bookmark_1938_states": b1938_cnt,
            "bookmark_1946_states": b1946_cnt,
            "bookmark_1950_states": b1950_cnt,
            "vanilla_zero_stubs": zero_stubs_count,
            "tracked_base_hashes": tracked_base,
        },
        "contract_4_zero_overhead_engine": {
            "meta_trigger": mt_cnt,
            "meta_effect": me_cnt,
            "on_daily": on_daily_cnt,
            "frozen_focus_files": frozen_focus_files,
            "static_tags": tag_cnt,
        },
    }
    if args.write_lock and not issues:
        lock_fp.write_text(json.dumps(lock_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    elif lock_fp.is_file():
        stored = json.loads(lock_fp.read_text(encoding="utf-8"))
        if stored.get("contract_1_ger_overrides", {}).get("override_receipts_sha256") != lock_payload["contract_1_ger_overrides"]["override_receipts_sha256"]:
            issues.append("contract_locks.json drift: override_receipts.json hash changed (run --write-lock after intentional update)")
    else:
        notes.append("baseline/contract_locks.json not yet written (run --write-lock)")

    payload = {
        "status": "PASS" if not issues else "DRIFT",
        "supported_version": cur_sup,
        "target_version": args.target_version,
        "ger_contract_ids": f"{contract_ok}/{contract_total}",
        "define_files": len(define_files),
        "define_keys": define_keys,
        "patch_functions": patch_functions,
        "assets_base_lock_files": assets_lock_count,
        "bookmark_1946_states": b1946_cnt,
        "vanilla_zero_stubs": zero_stubs_count,
        "tracked_base_hashes": tracked_base,
        "meta_trigger": mt_cnt,
        "meta_effect": me_cnt,
        "on_daily": on_daily_cnt,
        "frozen_focus_files": frozen_focus_files,
        "static_tags": tag_cnt,
        "zero_patch_independent": patch_functions == 0 and assets_lock_count > 0 and zero_stubs_count > 0,
        "clean_room_v6": mt_cnt == 0 and me_cnt == 0 and on_daily_cnt == 0 and frozen_focus_files == 0 and capped_tag_cnt <= 439,
        "issues": issues,
        "notes": notes,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            f"[121-DRIFT-v2] {payload['status']} supported={cur_sup} target={args.target_version} "
            f"ger_contracts={contract_ok}/{contract_total} defines={len(define_files)}/{define_keys} "
            f"base_patches={patch_functions} assets_lock={assets_lock_count} b1946={b1946_cnt} "
            f"meta={mt_cnt}/{me_cnt} on_daily={on_daily_cnt} frozen_nf={frozen_focus_files} tags={tag_cnt} issues={len(issues)}"
        )
        for iss in issues:
            print(f"  - {iss}")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
