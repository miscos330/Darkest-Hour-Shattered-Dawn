"""Rewrite every release-version site at once: python -X utf8 tools/bump_version.py 6.3.0

Sites come from dhge_version.VERSION_SITES (tools VERSION constant, mod/descriptor.mod,
tools/tag_registry.json mod_version, both DHGE_MENU_VERSION banners, and the "Current
Release Status" heading of docs/HISTORICAL_PHOTO_CREDITS.txt). Files are edited as bytes,
so BOMs and line endings stay as they are. Every site is matched and rewritten in memory
first; if any site is missing, ambiguous or out of step with the others, nothing is written.

The credits ledger gets a new "## Current Release Status" section; the previous one is
demoted to "### Release Status". Its text is a FILL placeholder unless --credits-note is
given, because the photo count of a release is only known when the release is assembled.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from dhge_version import ROOT, VERSION_SITES, VersionSite, parse_version, read_version_sites, version_site_mismatches  # noqa: E402

CREDITS_REL = "docs/HISTORICAL_PHOTO_CREDITS.txt"


def default_credits_note(new: str) -> str:
    return f"Release `v{new}`: FILL in the number of new historical photographs and new image files before release."


def _newline_of(data: bytes) -> bytes:
    return b"\r\n" if b"\r\n" in data else b"\n"


def rewrite_site(site: VersionSite, data: bytes, old: str, new: str, credits_note: str) -> bytes:
    matches = list(re.finditer(site.pattern, data))
    if len(matches) != 1:
        raise ValueError(f"{site.rel}: expected exactly one version match, found {len(matches)}")
    m = matches[0]
    if m.group(1).decode("ascii") != old:
        raise ValueError(f"{site.rel}: carries {m.group(1).decode('ascii')!r}, expected {old!r}")
    if site.rel == CREDITS_REL:
        nl = _newline_of(data)
        old_hdr = f"## Current Release Status (`v{old}`)".encode("utf-8")
        if not data.startswith(old_hdr, m.start()):
            raise ValueError(f"{site.rel}: heading is not the plain '## Current Release Status' form")
        block = (
            f"## Current Release Status (`v{new}`)".encode("utf-8")
            + nl
            + f"- {credits_note}".encode("utf-8")
            + nl
            + nl
            + f"### Release Status (`v{old}`)".encode("utf-8")
        )
        return data[: m.start()] + block + data[m.start() + len(old_hdr) :]
    return data[: m.start(1)] + new.encode("ascii") + data[m.end(1) :]


def plan_bump(root: Path, new: str, credits_note: str | None = None) -> tuple[str, dict[Path, bytes]]:
    """Return (old_version, {path: new_bytes}) without touching the disk; raise ValueError on any problem."""
    new_t = parse_version(new)
    found = read_version_sites(root)
    bad = {rel: vs for rel, vs in found.items() if len(vs) != 1}
    if bad:
        raise ValueError("version sites missing or ambiguous: " + "; ".join(f"{r} -> {v}" for r, v in bad.items()))
    olds = {vs[0] for vs in found.values()}
    if len(olds) != 1:
        raise ValueError("version sites disagree before the bump: " + "; ".join(f"{r}={v[0]}" for r, v in found.items()))
    old = olds.pop()
    if new_t <= parse_version(old):
        raise ValueError(f"new version {new} must be greater than the current {old}")
    note = credits_note or default_credits_note(new)
    out: dict[Path, bytes] = {}
    for site in VERSION_SITES:
        fp = root / site.rel
        out[fp] = rewrite_site(site, fp.read_bytes(), old, new, note)
    return old, out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bump the Shattered Dawn release version in every version site.")
    ap.add_argument("new_version", help="MAJOR.MINOR.PATCH, e.g. 6.3.0")
    ap.add_argument("--root", type=Path, default=ROOT, help="repository root to rewrite (default: this checkout)")
    ap.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    ap.add_argument("--credits-note", default=None, help="sentence for the new credits section (default: FILL placeholder)")
    args = ap.parse_args(argv)

    try:
        old, plan = plan_bump(args.root, args.new_version, args.credits_note)
    except ValueError as exc:
        print(f"[bump_version] REFUSED: {exc}", file=sys.stderr)
        return 2

    for fp in plan:
        print(f"[bump_version] {old} -> {args.new_version}: {fp.relative_to(args.root).as_posix()}")
    if args.dry_run:
        print("[bump_version] dry run, nothing written")
        return 0
    for fp, data in plan.items():
        fp.write_bytes(data)
    problems = version_site_mismatches(args.root, args.new_version)
    if problems:
        print("[bump_version] FAIL after write:", *problems, sep="\n  ", file=sys.stderr)
        return 1
    if args.credits_note is None:
        print(f"[bump_version] reminder: fill in the photo count in {CREDITS_REL}")
    print("[bump_version] OK; public docs (README*, CHANGELOG, wiki, Workshop) are not touched by this script")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
