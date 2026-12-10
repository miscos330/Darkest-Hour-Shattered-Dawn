"""Standalone CI-safe offline linter for Darkest Hour: Shattered Dawn (v5.0.0 Gold).

Runs without requiring local Steam Workshop installations:
1. Verifies brace balance across all mod/**/*.txt, .gui, .gfx files.
2. Verifies UTF-8 BOM + 100% EN/CN localisation key parity, zero bare currency £, and zero '@' / forbidden words on overlay loc.
3. Verifies mod/descriptor.mod and mod/thumbnail.png (600x600, < 1 MB).
4. Verifies zero forbidden brand/meta/third-party words across public docs & .github/.
5. [no-native-binary-guard] Verifies zero .dll/.exe/.ps1/.bat/.cmd/.sh inside mod/ or release_standalone/.
6. [doc-metric-drift-guard] Verifies README, README_EN, Wiki Home & Steam Workshop BBCode stay synced to v5.1.2 & 436 TAGs.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
MOD = ROOT / "mod"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pdx_parser import check_brace_balance

LINE_KEY_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"((?:[^"\\]|\\.)*)"')
STRICT_LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')
HDR_LOC_LINE_RE = re.compile(r"^\s*l_(english|simp_chinese):\s*(?:#.*)?$")
FORBIDDEN_PUBLIC_RE = re.compile(
    r"原作者|作者|贡献者|\bauthor\b|\bcontributor\b|\bGemini\b|\bCodex\b|\bClaude\b"
    r"|Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展"
    r"|Kaiserredux|\bKaiserreich\b|\bKX\b|\bKR\b|\bTNO\b",
    re.I,
)
LOC_AT_RE = re.compile(r"@(?![A-Z0-9]{3}\b)")
BARE_POUND_RE = re.compile(r"£[0-9]")
FORBIDDEN_NATIVE_EXTS = frozenset({".dll", ".exe", ".ps1", ".bat", ".cmd", ".sh"})


def _load_promoted_base_files() -> set[str]:
    fp = ROOT / "baseline" / "v500_promoted_base_files.json"
    if not fp.is_file():
        return set()
    try:
        return {str(x).lower() for x in json.loads(fp.read_text(encoding="utf-8")).get("files", [])}
    except Exception:
        return set()


def check_mod_braces(errors: list[str]) -> int:
    checked = 0
    for ext in ("*.txt", "*.gui", "*.gfx"):
        for fp in sorted(MOD.rglob(ext)):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            ok, errs = check_brace_balance(txt)
            checked += 1
            if not ok:
                errors.append(f"[brace] {fp.relative_to(ROOT).as_posix()}: {errs[0]}")
    return checked


def check_localisation(errors: list[str]) -> tuple[int, int]:
    promoted = _load_promoted_base_files()
    en_keys: set[str] = set()
    cn_keys: set[str] = set()
    for lang, expected_hdr, bucket in [
        ("english", "l_english:", en_keys),
        ("simp_chinese", "l_simp_chinese:", cn_keys),
    ]:
        ldir = MOD / "localisation" / lang
        for fp in sorted(ldir.rglob("*.yml")):
            raw = fp.read_bytes()
            rel = fp.relative_to(ROOT).as_posix()
            mod_rel_l = fp.relative_to(MOD).as_posix().lower()
            is_promoted_base = mod_rel_l in promoted
            if not raw.startswith(b"\xef\xbb\xbf"):
                errors.append(f"[loc-bom] {rel}: missing UTF-8 BOM")
                txt = raw.decode("utf-8", errors="ignore")
            else:
                txt = raw[3:].decode("utf-8")
            lines = txt.splitlines()
            if not lines or lines[0].strip() != expected_hdr:
                errors.append(f"[loc-hdr] {rel}: expected first line '{expected_hdr}'")
            for lno, ln in enumerate(lines, 1):
                st = ln.strip()
                if not st or st.startswith("#") or HDR_LOC_LINE_RE.match(ln):
                    continue
                m = STRICT_LOC_LINE_RE.match(ln)
                if not m:
                    errors.append(f"[loc-line-format] {rel}:{lno}: malformed .yml line truncates subsequent keys: {st[:80]}")
                    break
                k, val = m.group(1), m.group(2)
                bucket.add(k)
                if BARE_POUND_RE.search(val):
                    errors.append(f"[loc-texticon-guard] {rel}:{lno} ({k}): bare currency '£' before digit")
                if not is_promoted_base:
                    if LOC_AT_RE.search(val):
                        errors.append(f"[loc-at] {rel}:{lno} ({k}): stray '@' parsed as flag icon")
                    bm = FORBIDDEN_PUBLIC_RE.search(val)
                    if bm:
                        errors.append(f"[loc-word] {rel}:{lno} ({k}): forbidden word '{bm.group(0)}'")
    only_en = sorted(en_keys - cn_keys)
    only_cn = sorted(cn_keys - en_keys)
    if only_en:
        errors.append(f"[loc-parity] {len(only_en)} keys in english missing from simp_chinese: {only_en[:8]}")
    if only_cn:
        errors.append(f"[loc-parity] {len(only_cn)} keys in simp_chinese missing from english: {only_cn[:8]}")
    return len(en_keys), len(cn_keys)


def check_descriptor_and_thumb(errors: list[str]) -> None:
    desc = (MOD / "descriptor.mod").read_text(encoding="utf-8")
    for req in (
        'name="Darkest Hour: Shattered Dawn"',
        'supported_version="1.20.*"',
        'picture="thumbnail.png"',
    ):
        if req not in desc:
            errors.append(f"[descriptor] missing {req}")
    thumb = MOD / "thumbnail.png"
    if not thumb.is_file():
        errors.append("[thumbnail] missing mod/thumbnail.png")
    else:
        if thumb.stat().st_size >= 1024 * 1024:
            errors.append(f"[thumbnail] exceeds 1 MB ({thumb.stat().st_size} bytes)")
        try:
            from PIL import Image

            with Image.open(thumb) as im:
                if im.size != (600, 600):
                    errors.append(f"[thumbnail] expected 600x600, got {im.size}")
        except ImportError:
            pass


def check_public_docs(errors: list[str]) -> int:
    docs: list[Path] = [
        ROOT / "README.md",
        ROOT / "README_EN.md",
        ROOT / "CHANGELOG.md",
    ]
    for sub in ("docs/wiki", "docs/workshop", "docs/release", ".github"):
        p = ROOT / sub
        if p.is_dir():
            docs.extend(sorted(f for f in p.rglob("*") if f.is_file()))
    checked = 0
    for fp in docs:
        if not fp.is_file():
            continue
        checked += 1
        rel = fp.relative_to(ROOT).as_posix()
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        for m in FORBIDDEN_PUBLIC_RE.finditer(txt):
            errors.append(f"[public-doc] {rel}: forbidden word '{m.group(0)}'")
    return checked


def check_no_native_binaries(errors: list[str]) -> int:
    """[no-native-binary-guard] Forbid .dll/.exe/.ps1/.bat/.cmd/.sh inside mod/ or release_standalone/ShatteredDawn/."""
    checked = 0
    for base in (MOD, ROOT / "release_standalone" / "ShatteredDawn"):
        if not base.is_dir():
            continue
        for fp in base.rglob("*"):
            if not fp.is_file():
                continue
            checked += 1
            if fp.suffix.lower() in FORBIDDEN_NATIVE_EXTS:
                errors.append(f"[no-native-binary-guard] forbidden executable/script in mod payload: {fp.relative_to(ROOT).as_posix()}")
    return checked


def check_doc_metric_drift(errors: list[str]) -> None:
    """[doc-metric-drift-guard] Verify flagship docs reference current version v5.1.2 and 436 TAGs."""
    for rel in (
        "README.md",
        "README_EN.md",
        "docs/wiki/Home.md",
        "docs/workshop/STEAM_WORKSHOP_CN.bbcode",
        "docs/workshop/STEAM_WORKSHOP_EN.bbcode",
    ):
        fp = ROOT / rel
        if not fp.is_file():
            errors.append(f"[doc-metric-drift-guard] missing {rel}")
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        if "v5.1.2" not in txt:
            errors.append(f"[doc-metric-drift-guard] {rel}: missing current version marker 'v5.1.2'")
        if "436" not in txt:
            errors.append(f"[doc-metric-drift-guard] {rel}: missing current static TAG count '436'")


def main() -> int:
    errors: list[str] = []
    braces = check_mod_braces(errors)
    en_n, cn_n = check_localisation(errors)
    check_descriptor_and_thumb(errors)
    docs_n = check_public_docs(errors)
    bin_n = check_no_native_binaries(errors)
    check_doc_metric_drift(errors)
    print(
        f"[CI-LINT] braces={braces}, loc_en={en_n}, loc_cn={cn_n}, "
        f"public_docs={docs_n}, payload_files_checked={bin_n}, errors={len(errors)}"
    )
    for e in errors[:40]:
        print("  ERROR:", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
