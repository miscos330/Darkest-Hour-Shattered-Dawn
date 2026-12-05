"""Build controlled history overrides for DH countries (injects DHGE recruit_character lines).

Supports both single-country legacy schema and multi-country {"countries": [...]} schema.
Strictly SHA-256 checks each Darkest Hour original history/countries/<TAG> - <Name>.txt,
inserts DHGE character recruit_character lines at the exact anchor line, writes UTF-8
without BOM, and records a reproducible receipt at baseline/history_build_receipt.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_DH_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\3607150697")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def apply_history_patches(source_bytes: bytes, spec: dict) -> bytes:
    actual_sha = sha256_bytes(source_bytes)
    expected_sha = spec["expected_sha256"]
    if actual_sha != expected_sha:
        raise ValueError(
            f"DH source SHA-256 mismatch for {spec['source_relpath']}: "
            f"expected {expected_sha}, got {actual_sha}"
        )
    crlf = b"\r\n" in source_bytes
    nl = "\r\n" if crlf else "\n"
    text = source_bytes.decode("utf-8-sig" if source_bytes.startswith(b"\xef\xbb\xbf") else "utf-8")
    anchor = spec["anchor_line"]
    chars = spec.get("recruit_characters", [])
    if anchor not in text:
        raise ValueError(f"Anchor line not found in {spec['source_relpath']}: {anchor!r}")
    inject_lines = [anchor, "# === DHGE Recruited Characters (visible gated by route flags) ==="]
    for cid in chars:
        inject_lines.append(f"recruit_character = {cid}")
    out_text = text.replace(anchor, nl.join(inject_lines), 1)
    for rep in spec.get("text_replacements", []):
        old = rep["old"]
        new = rep["new"]
        if old not in out_text:
            raise ValueError(
                f"text_replacements target not found in {spec['source_relpath']}: {old!r}"
            )
        count = out_text.count(old)
        if count != 1:
            raise ValueError(
                f"text_replacements target matched {count} times (expected 1) in "
                f"{spec['source_relpath']}: {old!r}"
            )
        out_text = out_text.replace(old, new, 1)
    return out_text.encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build controlled DH history/countries overrides.")
    parser.add_argument("--dh", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--spec", type=Path, default=SCRIPT_DIR / "history_patches.json")
    parser.add_argument("--mod-dir", type=Path, default=PROJECT_ROOT / "mod")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "baseline" / "history_build_receipt.json")
    args = parser.parse_args()

    raw_spec = json.loads(args.spec.read_text(encoding="utf-8"))
    entries = raw_spec["countries"] if "countries" in raw_spec else [raw_spec]
    receipt_files: dict[str, dict] = {}
    total_chars = 0

    for spec in entries:
        src_rel = spec["source_relpath"]
        src_path = args.dh / src_rel
        if not src_path.exists():
            print(f"[ERROR] Missing DH source: {src_path}", file=sys.stderr)
            return 1
        out_bytes = apply_history_patches(src_path.read_bytes(), spec)
        out_path = args.mod_dir / src_rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)
        out_sha = sha256_bytes(out_bytes)
        chars_n = len(spec.get("recruit_characters", []))
        total_chars += chars_n
        receipt_files[src_rel.replace("\\", "/").lower()] = {
            "relpath": src_rel.replace("\\", "/"),
            "source_sha256": spec["expected_sha256"],
            "output_sha256": out_sha,
            "characters": chars_n,
        }
        print(f"[OK] Built {out_path} (characters={chars_n}, sha256={out_sha})")

    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(
        json.dumps({"files": receipt_files, "total_characters": total_chars}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] Wrote history receipt {args.receipt} (files={len(receipt_files)}, total_characters={total_chars})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
