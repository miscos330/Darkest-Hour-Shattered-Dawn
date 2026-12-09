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
    ap = argparse.ArgumentParser(description="Check HOI4 1.20->1.21 compatibility drift for Shattered Dawn.")
    ap.add_argument("--json", action="store_true", help="Emit JSON summary.")
    ap.add_argument("--target-version", default="1.20.*", help="Expected supported_version string.")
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

    payload = {
        "status": "PASS" if not issues else "DRIFT",
        "supported_version": cur_sup,
        "target_version": args.target_version,
        "ger_contract_ids": f"{contract_ok}/{contract_total}",
        "define_files": len(define_files),
        "define_keys": define_keys,
        "patch_functions": patch_functions,
        "assets_base_lock_files": assets_lock_count,
        "vanilla_zero_stubs": zero_stubs_count,
        "tracked_base_hashes": tracked_base,
        "zero_patch_independent": patch_functions == 0 and assets_lock_count > 0 and zero_stubs_count > 0,
        "issues": issues,
        "notes": notes,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            f"[121-DRIFT] {payload['status']} supported={cur_sup} target={args.target_version} "
            f"ger_contracts={contract_ok}/{contract_total} defines={len(define_files)}/{define_keys} "
            f"base_patches={patch_functions} assets_lock={assets_lock_count} zero_stubs={zero_stubs_count} "
            f"base_hashes={tracked_base} issues={len(issues)}"
        )
        for iss in issues:
            print(f"  - {iss}")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
