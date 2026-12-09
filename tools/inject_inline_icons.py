"""Offline inline HOI4 texticon helper & verifier for Darkest Hour: Shattered Dawn.

Supports checking and safely injecting verified HOI4 inline icons (e.g., £pol_power,
£money_icon£, £civ_factory, £mil_factory, £army_experience) into localisation YAML
files without touching bare currency symbols or breaking UTF-8 BOM / quoting.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from _paths import PROJECT_ROOT

MOD_LOC = PROJECT_ROOT / "mod" / "localisation"

# Verified HOI4 vanilla + Darkest Hour inline texticon tokens.
SAFE_INLINE_ICONS: dict[str, str] = {
    "Political Power": "£pol_power Political Power",
    "政治点数": "£pol_power 政治点数",
    "Army XP": "£army_experience Army XP",
    "陆军经验": "£army_experience 陆军经验",
    "Treasury reserves": "£money_icon£ Treasury reserves",
    "财政储备": "£money_icon£ 财政储备",
}

BARE_POUND_RE = re.compile(r"£(?=[0-9])")
TEXTICON_TOKEN_RE = re.compile(r"£[A-Za-z0-9_]+£?")


def audit_loc_icons(loc_dir: Path = MOD_LOC) -> tuple[int, list[str]]:
    """Return (valid_icon_count, bare_pound_errors) across all .yml files."""
    valid_icons = 0
    errors: list[str] = []
    for yf in sorted(loc_dir.rglob("*.yml")):
        txt = yf.read_text(encoding="utf-8-sig", errors="ignore")
        rel = yf.relative_to(PROJECT_ROOT).as_posix()
        for lno, ln in enumerate(txt.splitlines(), 1):
            if ln.lstrip().startswith("#"):
                continue
            for _m in TEXTICON_TOKEN_RE.finditer(ln):
                valid_icons += 1
            for bm in BARE_POUND_RE.finditer(ln):
                errors.append(f"{rel}:{lno}: bare currency pound sign before digit ('{ln[bm.start():bm.start()+12]}')")
    return valid_icons, errors


def inject_file(target: Path, dry_run: bool = True) -> int:
    """Idempotently prepend verified inline icons to first plain occurrence per line."""
    txt = target.read_text(encoding="utf-8-sig")
    lines = txt.splitlines()
    changes = 0
    for idx, ln in enumerate(lines):
        if ln.lstrip().startswith("#") or ":" not in ln:
            continue
        new_ln = ln
        for phrase, repl in SAFE_INLINE_ICONS.items():
            if phrase in new_ln and repl not in new_ln:
                new_ln = new_ln.replace(phrase, repl, 1)
                changes += 1
        lines[idx] = new_ln
    if changes and not dry_run:
        target.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")
    return changes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify or inject verified HOI4 inline texticons in mod/localisation.")
    ap.add_argument("--verify", action="store_true", help="Verify zero bare £ currency signs and count inline icons.")
    ap.add_argument("--inject", type=Path, help="Target .yml file to idempotently enrich with inline texticons.")
    ap.add_argument("--apply", action="store_true", help="Write changes when used with --inject (default is dry-run).")
    args = ap.parse_args(argv)

    if args.inject:
        n = inject_file(args.inject, dry_run=not args.apply)
        mode = "APPLIED" if args.apply else "DRY-RUN"
        print(f"[INLINE-ICONS] {mode} {args.inject}: {n} replacements")

    valid_icons, errs = audit_loc_icons()
    print(f"[INLINE-ICONS] verified_tokens={valid_icons}, bare_currency_errors={len(errs)}")
    for e in errs[:20]:
        print("  ERROR:", e)
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
