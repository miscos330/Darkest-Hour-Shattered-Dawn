"""Standalone CI-safe offline linter for Darkest Hour: Shattered Dawn (v5.0.0 Gold).

Runs without requiring local Steam Workshop installations:
1. Verifies brace balance across all mod/**/*.txt, .gui, .gfx files.
2. Verifies UTF-8 BOM + 100% EN/CN localisation key parity, zero bare currency £, and zero '@' / forbidden words on overlay loc.
3. Verifies mod/descriptor.mod and mod/thumbnail.png (600x600, < 1 MB).
4. Verifies zero forbidden brand/meta/third-party words across public docs & .github/.
5. [no-native-binary-guard] Verifies zero .dll/.exe/.ps1/.bat/.cmd/.sh inside mod/ or release_standalone/.
6. [doc-metric-drift-guard] Verifies README, README_EN, Wiki Home & Steam Workshop BBCode stay synced to the current
   release (tools/dhge_version.py) and the public country count (static TAGs in mod/common/country_tags, checked against
   tools/puppet_registry.json and the TAGs of the 1950 start in tools/tag_registry.json).
7. [fill-placeholder] Verifies no public doc (the set in 4. plus docs/HISTORICAL_PHOTO_CREDITS.txt) still carries
   the "FILL in ..." credits note that tools/bump_version.py writes when --credits-note is not given.
8. [workshop-text] Verifies every Workshop text fits WORKSHOP_TEXT_MAX_BYTES as uploaded (CRLF) and has no backtick.
9. [credits-figures] Verifies CREDITS_AND_ATTRIBUTION.md names the current release and is the text that
   tools/build_standalone_release.py writes. That text has no counted figures.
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

from bump_version import CREDITS_REL, default_credits_note
from dhge_version import VERSION, version_tag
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
# Game texts in which a word of FORBIDDEN_PUBLIC_RE has its ordinary meaning: key -> the exact words allowed there.
LOC_WORD_EXCEPTIONS = {
    "DHGE_b50.24.d0": "Its author's chair",  # the writer of a speech
    "p8somk.4.a": "Follow the pass to its author.",
    "p8w_urm_f16_desc": "Its author has retired.",
    "p12_FBR_leader": "Claude Auchinleck",  # the British general
    "p19_fbr_f01_desc": "Claude Auchinleck",
    "p19_ereb.6.d": "Claude Auchinleck",
    "p13_rus16.13.t": "Doomsday Codex",  # an old manuscript
    "p13_rus16.13.desc": "apocalyptic codex",
    "p8w_vyk_f1_desc": "耕作者",  # tillers
    "p14_mbf_f12_desc": "合作者",  # collaborators
    "p19_mvp_03_desc": "协作者",
}
LOC_AT_RE = re.compile(r"@(?![A-Z0-9]{3}\b)")
BARE_POUND_RE = re.compile(r"£[0-9]")
FORBIDDEN_NATIVE_EXTS = frozenset({".dll", ".exe", ".ps1", ".bat", ".cmd", ".sh"})
PUPPET_REGISTRY = SCRIPT_DIR / "puppet_registry.json"
TAG_REGISTRY = SCRIPT_DIR / "tag_registry.json"
MOD_CREDITS_REL = "CREDITS_AND_ATTRIBUTION.md"
# The Workshop refused descriptions of 9,508 and 9,495 bytes (v4.3.1) and kept one of 7,558 bytes unchanged (v6.6.0).
# docs/workshop/STEAM_RELEASE_CHECKLIST.md quotes this number; tools/test_v630_infra_tools.py compares the two.
WORKSHOP_TEXT_MAX_BYTES = 7500
_PROBE_VERSION = "0.0.0"


def _fill_placeholder_re() -> re.Pattern[str]:
    """The exact sentence bump_version.default_credits_note() writes, with any MAJOR.MINOR.PATCH in place."""
    head, tail = default_credits_note(_PROBE_VERSION).split(_PROBE_VERSION, 1)
    return re.compile(re.escape(head) + r"\d+\.\d+\.\d+" + re.escape(tail))


FILL_PLACEHOLDER_RE = _fill_placeholder_re()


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
    used_exceptions: set[str] = set()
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
                    allowed = LOC_WORD_EXCEPTIONS.get(k)
                    if allowed is not None and allowed in val:
                        used_exceptions.add(k)
                        val = val.replace(allowed, " ", 1)
                    bm = FORBIDDEN_PUBLIC_RE.search(val)
                    if bm:
                        errors.append(f"[loc-word] {rel}:{lno} ({k}): forbidden word '{bm.group(0)}'")
    for k in sorted(set(LOC_WORD_EXCEPTIONS) - used_exceptions):
        errors.append(f"[loc-word] exception for {k} no longer matches a text; remove it")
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


def public_doc_files() -> list[Path]:
    docs: list[Path] = [
        ROOT / "README.md",
        ROOT / "README_EN.md",
        ROOT / "CHANGELOG.md",
    ]
    for sub in ("docs/wiki", "docs/workshop", "docs/release", ".github"):
        p = ROOT / sub
        if p.is_dir():
            docs.extend(sorted(f for f in p.rglob("*") if f.is_file()))
    return docs


def check_public_docs(errors: list[str]) -> int:
    checked = 0
    for fp in public_doc_files():
        if not fp.is_file():
            continue
        checked += 1
        rel = fp.relative_to(ROOT).as_posix()
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        for m in FORBIDDEN_PUBLIC_RE.finditer(txt):
            errors.append(f"[public-doc] {rel}: forbidden word '{m.group(0)}'")
    return checked


def check_fill_placeholders(errors: list[str], files: list[Path] | None = None) -> int:
    """[fill-placeholder] A bump_version credits note left as "FILL in ..." must never ship."""
    if files is None:
        files = public_doc_files() + [ROOT / CREDITS_REL]
    checked = 0
    for fp in files:
        if not fp.is_file():
            continue
        checked += 1
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        for lno, line in enumerate(txt.splitlines(), 1):
            if FILL_PLACEHOLDER_RE.search(line):
                rel = fp.relative_to(ROOT).as_posix() if fp.is_relative_to(ROOT) else str(fp)
                errors.append(f"[fill-placeholder] {rel}:{lno}: bump_version placeholder not filled in: {line.strip()[:120]}")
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


def start_1950_tags() -> dict[str, list[str]]:
    """File in common/country_tags -> the TAGs it declares for the 1950 start. Release decisions do not cover them."""
    return json.loads(TAG_REGISTRY.read_text(encoding="utf-8"))["start_1950_tags"]


def public_country_count(errors: list[str]) -> int | None:
    """Country count quoted by the public docs ("479 countries").

    It is every TAG in mod/common/country_tags minus the D01-D50 dynamic slots and the event-only China
    guerrilla HQs. Each one must either have release decisions or be a named TAG of the 1950 start.
    """
    from generate_global_puppets import EVENT_ONLY_TAGS

    declared: dict[str, set[str]] = {}
    for fp in sorted((MOD / "common" / "country_tags").glob("*.txt")):
        declared[fp.name] = set(re.findall(r"^\s*([A-Z0-9]{3})\s*=", fp.read_text(encoding="utf-8-sig"), re.M))
    new = start_1950_tags()
    for name, tags in new.items():
        if declared.get(name, set()) != set(tags):
            errors.append(f"[doc-metric-drift-guard] {name}: TAGs differ from start_1950_tags in {TAG_REGISTRY.name}")
    countries = {t for tags in declared.values() for t in tags if not re.fullmatch(r"D\d{2}", t)} - set(EVENT_ONLY_TAGS)
    if release_country_count(errors) is None:
        return None
    covered = set(json.loads(PUPPET_REGISTRY.read_text(encoding="utf-8"))["tags"])
    diff = countries ^ (covered | {t for tags in new.values() for t in tags})
    if diff:
        errors.append(f"[doc-metric-drift-guard] TAGs without release decisions, or only in a registry: {sorted(diff)}")
    return len(countries)


def release_country_count(errors: list[str], registry: Path = PUPPET_REGISTRY) -> int | None:
    """Number of countries covered by the release decisions of tools/generate_global_puppets.py (puppet_registry.json).

    These are the countries that the 1933, 1938 and 1946 starts use. tag_registry.json also counts the event-only
    China guerrilla HQs (EVENT_ONLY_TAGS = DJZ/LPA/LSW) as active statics, so its active_static_total is 3 higher.
    """
    if not registry.is_file():
        errors.append(f"[doc-metric-drift-guard] missing {registry.name}; cannot derive the public country count")
        return None
    reg = json.loads(registry.read_text(encoding="utf-8"))
    n = len(reg.get("tags", {}))
    stated = reg.get("stats", {}).get("real_static_tags")
    if stated != n:
        errors.append(f"[doc-metric-drift-guard] {registry.name}: stats.real_static_tags={stated} but tags has {n} entries")
    return n


def check_doc_metric_drift(errors: list[str]) -> None:
    """[doc-metric-drift-guard] Verify flagship docs reference the current version and the public country count."""
    marker = version_tag(VERSION)
    marker_re = re.compile(r"(?<![\w.])" + re.escape(marker) + r"(?![\w])(?!\.\d)")
    n_countries = public_country_count(errors)
    count_re = re.compile(rf"(?<![\d.,]){n_countries}(?![\d])") if n_countries is not None else None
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
        if not marker_re.search(txt):
            errors.append(f"[doc-metric-drift-guard] {rel}: missing current version marker '{marker}'")
        if count_re is not None and not count_re.search(txt):
            errors.append(f"[doc-metric-drift-guard] {rel}: missing current country count '{n_countries}'")


def uploaded_size(raw: bytes) -> int:
    """Bytes of a text as the Workshop edit form sends it: UTF-8 with CRLF line ends."""
    return len(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def check_workshop_texts(errors: list[str]) -> int:
    """[workshop-text] Length and backticks of docs/workshop/**/*.bbcode."""
    checked = 0
    for fp in sorted((ROOT / "docs" / "workshop").rglob("*.bbcode")):
        checked += 1
        rel = fp.relative_to(ROOT).as_posix()
        raw = fp.read_bytes()
        size = uploaded_size(raw)
        if size > WORKSHOP_TEXT_MAX_BYTES:
            errors.append(f"[workshop-text] {rel}: {size:,} bytes with CRLF, limit {WORKSHOP_TEXT_MAX_BYTES:,}")
        if b"`" in raw:
            errors.append(f"[workshop-text] {rel}: BBCode shows a backtick as it is")
    return checked


def check_credits_figures(errors: list[str]) -> None:
    """[credits-figures] CREDITS_AND_ATTRIBUTION.md names the release and is what the next build would write."""
    from build_standalone_release import render_credits_text

    fp = ROOT / MOD_CREDITS_REL
    if not fp.is_file():
        errors.append(f"[credits-figures] missing {MOD_CREDITS_REL}")
        return
    txt = fp.read_text(encoding="utf-8")
    if not txt.split("\n", 1)[0].rstrip().endswith(f"({version_tag(VERSION)})"):
        errors.append(f"[credits-figures] {MOD_CREDITS_REL}: the title does not name {version_tag(VERSION)} (run tools/build_standalone_release.py --preserve-base)")
    got, want = txt.splitlines(), (render_credits_text(VERSION).strip() + "\n").splitlines()
    if got != want:
        no = next((i for i, (a, b) in enumerate(zip(got, want), 1) if a != b), min(len(got), len(want)) + 1)
        errors.append(f"[credits-figures] {MOD_CREDITS_REL}:{no}: differs from render_credits_text in tools/build_standalone_release.py")


def main() -> int:
    errors: list[str] = []
    braces = check_mod_braces(errors)
    en_n, cn_n = check_localisation(errors)
    check_descriptor_and_thumb(errors)
    docs_n = check_public_docs(errors)
    fill_n = check_fill_placeholders(errors)
    bin_n = check_no_native_binaries(errors)
    check_doc_metric_drift(errors)
    check_workshop_texts(errors)
    check_credits_figures(errors)
    print(
        f"[CI-LINT] braces={braces}, loc_en={en_n}, loc_cn={cn_n}, "
        f"public_docs={docs_n}, fill_checked={fill_n}, payload_files_checked={bin_n}, errors={len(errors)}"
    )
    for e in errors[:40]:
        print("  ERROR:", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
