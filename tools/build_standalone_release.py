"""Build and verify the self-contained single-subscription standalone package for
Darkest Hour: Shattered Dawn (至暗时刻：破碎黎明).

v5.0.0 Zero-Patch Standalone Architecture:
  1. Tier-B Binary/Map/State Layer (locked in baseline/assets_base_lock.json)
  2. Shattered Dawn Complete Script/UI/Loc Source Layer (mod/ — 100% self-contained)
  3. Vanilla zero-byte stubs (tools/vanilla_zero_stubs.json — 0 runtime base_patches!)
  4. Standalone descriptor.mod (ZERO dependencies, authoritative replace_path entries from
     tools/descriptor_template.json, supported_version="1.20.*")

Safe incremental mode (--preserve-base, auto-enabled if Workshop directories are absent):
  NEVER deletes or rmtrees release_standalone/ShatteredDawn; preserves all Tier-B assets,
  syncs 100% of current mod/ files, prunes deleted overlay files via .dhge_build_manifest.json,
  materializes tools/vanilla_zero_stubs.json, regenerates descriptor.mod / dhge_standalone.mod /
  dynamic CREDITS_AND_ATTRIBUTION.md, and SHA-256 verifies every overlay file in parallel.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _paths import DEFAULT_DH_CN_DIR, DEFAULT_DH_DIR  # noqa: E402
import ci_public_lint  # noqa: E402
from dhge_version import VERSION, version_site_mismatches  # noqa: E402

ROOT = _TOOLS_DIR.parent
DH_BASE = DEFAULT_DH_DIR
DH_CN = DEFAULT_DH_CN_DIR
MOD_DIR = ROOT / "mod"
DESCRIPTOR_TEMPLATE = _TOOLS_DIR / "descriptor_template.json"
ZERO_STUBS_JSON = _TOOLS_DIR / "vanilla_zero_stubs.json"
ASSETS_LOCK_JSON = ROOT / "baseline" / "assets_base_lock.json"
OUT_ROOT = ROOT / "release_standalone"
OUT_MOD = OUT_ROOT / "ShatteredDawn"
OUT_DOTMOD = OUT_ROOT / "dhge_standalone.mod"
BUILD_MANIFEST = OUT_ROOT / ".dhge_build_manifest.json"

MOD_NAME = "Darkest Hour: Shattered Dawn"
# HOI4 keys mods by name=, so a local stub named like the Workshop item makes the launcher drop one of them
# and the game can start without the mod. The package's own descriptor.mod keeps MOD_NAME.
LOCAL_STUB_NAME = f"{MOD_NAME} (local build)"
SUPPORTED_VERSION = "1.20.*"

SKIP_REL = {"descriptor.mod"}
STRAY_ROOT_AUDIT_FILES = frozenset({"loc_breaks.tsv", "loc_missing.tsv"})
EXTRA_REPLACE_PATHS = ["common/scripted_guis", "common/units/names_railway_guns"]
COLD_BACKUP_BASE = ROOT / "_cold_backup" / "ShatteredDawn_v202_raw"
GIT_SCOPE = ("mod", "tools")


def git_state(root: Path = ROOT, scope: tuple[str, ...] = GIT_SCOPE) -> dict:
    """HEAD commit plus the uncommitted entries under ``scope`` (``git status --porcelain -- mod tools``).

    Never raises: without git or outside a repository ``commit``/``dirty`` stay None and
    ``error`` says why, so a dev build still runs and its receipt shows the state as unknown.
    """
    state: dict = {"commit": None, "dirty": None, "dirty_entries": [], "scope": list(scope), "error": None}

    def _git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )

    try:
        head = _git("rev-parse", "--verify", "HEAD")
        if head.returncode != 0:
            state["error"] = head.stderr.strip()[:300] or f"git rev-parse exited {head.returncode}"
            return state
        status = _git("status", "--porcelain", "--", *scope)
    except (OSError, subprocess.TimeoutExpired) as exc:
        state["error"] = f"{type(exc).__name__}: {exc}"
        return state
    state["commit"] = head.stdout.strip()
    if status.returncode != 0:
        state["error"] = status.stderr.strip()[:300] or f"git status exited {status.returncode}"
        return state
    entries = [ln for ln in status.stdout.splitlines() if ln.strip()]
    state["dirty"] = bool(entries)
    state["dirty_entries"] = entries
    return state


def release_preflight(root: Path = ROOT) -> tuple[bool, str, dict]:
    """--release gate: only a readable, clean mod/ + tools/ tree may be packaged."""
    st = git_state(root)
    if st["commit"] is None or st["dirty"] is None:
        return False, f"cannot read git state ({st['error']}); a release build needs a committed, clean tree", st
    if st["dirty"]:
        shown = "\n  ".join(st["dirty_entries"][:40])
        more = len(st["dirty_entries"]) - 40
        tail = f"\n  ... and {more} more" if more > 0 else ""
        return False, f"{len(st['dirty_entries'])} uncommitted entries under mod/ tools/:\n  {shown}{tail}", st
    return True, f"clean mod/ tools/ at {st['commit']}", st


def release_version_problems(version: str, root: Path = ROOT) -> list[str]:
    """--release gate: the package must carry the central version, and every version site must agree with it."""
    problems: list[str] = []
    if version != VERSION:
        problems.append(f"--version {version!r} is not the central version {VERSION!r} (tools/dhge_version.py)")
    problems.extend(version_site_mismatches(root, VERSION))
    problems.extend(fill_placeholder_problems(root))
    return problems


def fill_placeholder_problems(root: Path = ROOT) -> list[str]:
    """--release gate: a bump_version "FILL in ..." credits note left in a public text must not ship."""
    files = None
    if root.resolve() != ci_public_lint.ROOT.resolve():
        # Same set ci_public_lint.public_doc_files() + CREDITS_REL scans, rooted at the repo under test.
        files = [root / rel for rel in ("README.md", "README_EN.md", "CHANGELOG.md", ci_public_lint.CREDITS_REL)]
        for sub in ("docs/wiki", "docs/workshop", "docs/release", ".github"):
            if (root / sub).is_dir():
                files.extend(sorted(f for f in (root / sub).rglob("*") if f.is_file()))
    errors: list[str] = []
    ci_public_lint.check_fill_placeholders(errors, files)
    return errors


def descriptor_name(text: str) -> str | None:
    m = re.search(r'^\s*name\s*=\s*"([^"]*)"', text, re.M)
    return m.group(1) if m else None


def manifest_dirty_warning(manifest_fp: Path) -> str | None:
    """Warning line for --verify-only when the package on disk was built from uncommitted mod/ or tools/ files."""
    if not manifest_fp.is_file():
        return None
    try:
        man = json.loads(manifest_fp.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"[STANDALONE VERIFY] WARN: cannot read {manifest_fp.name} ({exc}); git state of this package unknown"
    if not isinstance(man, dict) or man.get("git_dirty") is not True:
        return None
    return (
        f"[STANDALONE VERIFY] WARN: this package was built from a dirty tree "
        f"(git_dirty=true, {man.get('git_dirty_count')} uncommitted entries under mod/ tools/ at "
        f"{man.get('git_commit')}); it is a dev build, not a release build"
    )


def git_manifest_fields(st: dict) -> dict:
    return {
        "git_commit": st.get("commit"),
        "git_dirty": st.get("dirty"),
        "git_dirty_count": len(st.get("dirty_entries") or []),
        "git_dirty_scope": st.get("scope"),
        "git_error": st.get("error"),
    }


def git_receipt_line(st: dict) -> str:
    if st.get("commit") is None:
        return f"- **源码提交**：无法读取（{st.get('error')}）"
    if st.get("dirty") is None:
        return f"- **源码提交**：`{st['commit']}`（`mod/`、`tools/` 改动状态无法读取：{st.get('error')}）"
    if st["dirty"]:
        return f"- **源码提交**：`{st['commit']}`（`mod/`、`tools/` 有 `{len(st['dirty_entries'])}` 处未提交改动，开发构建）"
    return f"- **源码提交**：`{st['commit']}`（`mod/`、`tools/` 无未提交改动）"


def receipt_path_for(version: str, root: Path = ROOT) -> Path:
    ver_compact = re.sub(r"[^0-9A-Za-z]", "", version) or "110"
    return root / f"docs/receipts/DHGE_v{ver_compact}_Standalone_打包回执.md"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_live_mod_stats(mod_dir: Path) -> dict[str, int]:
    """Count the focus trees, events, decisions, TAGs, icons and text keys of mod/ for the tests."""
    stats = {
        "focus_trees": 0,
        "focuses": 0,
        "events": 0,
        "decisions": 0,
        "bops": 0,
        "dynamic_modifiers": 0,
        "scripted_guis": 0,
        "custom_tags": 0,
        "base_tags": 0,
        "dynamic_tags": 0,
        "idea_icons": 0,
        "loc_en": 0,
        "loc_cn": 0,
    }
    nf_dir = mod_dir / "common" / "national_focus"
    if nf_dir.is_dir():
        for fp in nf_dir.glob("*.txt"):
            if fp.name == "DHGE_titlebar_styles.txt":
                continue
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["focus_trees"] += len(re.findall(r"^\s*focus_tree\s*=\s*\{", txt, re.M))
            stats["focuses"] += len(re.findall(r"^\s*(?:focus|shared_focus|joint_focus)\s*=\s*\{", txt, re.M))

    ev_dir = mod_dir / "events"
    if ev_dir.is_dir():
        for fp in ev_dir.rglob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["events"] += len(
                re.findall(r"^(?:country_event|news_event|state_event|unit_leader_event)\s*=\s*\{", txt, re.M)
            )

    dec_dir = mod_dir / "common" / "decisions"
    if dec_dir.is_dir():
        for fp in dec_dir.glob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["decisions"] += len(re.findall(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", txt, re.M))

    bop_dir = mod_dir / "common" / "bop"
    if bop_dir.is_dir():
        for fp in bop_dir.glob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["bops"] += len(re.findall(r"^[A-Za-z0-9_]+\s*=\s*\{", txt, re.M))

    dm_dir = mod_dir / "common" / "dynamic_modifiers"
    if dm_dir.is_dir():
        for fp in dm_dir.glob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["dynamic_modifiers"] += len(re.findall(r"^[A-Za-z0-9_]+\s*=\s*\{", txt, re.M))

    sg_dir = mod_dir / "common" / "scripted_guis"
    if sg_dir.is_dir():
        for fp in sg_dir.glob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            stats["scripted_guis"] += len(re.findall(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", txt, re.M))

    tag_dir = mod_dir / "common" / "country_tags"
    if tag_dir.is_dir():
        for fp in tag_dir.glob("*.txt"):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            # The layer also carries the base list (00_countries.txt) and the dynamic slots.
            if re.search(r"^\s*dynamic_tags\s*=\s*yes\b", txt, re.M):
                tag_key = "dynamic_tags"
            else:
                tag_key = "custom_tags" if fp.name.startswith("DHGE_") else "base_tags"
            stats[tag_key] += len(re.findall(r"^[A-Z0-9]{3}\s*=", txt, re.M))

    icon_dir = mod_dir / "gfx" / "interface" / "ideas"
    if icon_dir.is_dir():
        stats["idea_icons"] = len(list(icon_dir.rglob("*.png"))) + len(list(icon_dir.rglob("*.dds")))

    loc_key_re = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"', re.M)
    for lang, stat_key in (("english", "loc_en"), ("simp_chinese", "loc_cn")):
        ldir = mod_dir / "localisation" / lang
        if ldir.is_dir():
            # Distinct keys: some keys stand in two files, and not in the same number in both languages.
            keys: set[str] = set()
            for fp in ldir.rglob("*.yml"):
                keys.update(loc_key_re.findall(fp.read_text(encoding="utf-8-sig", errors="ignore")))
            stats[stat_key] = len(keys)

    return stats


def render_credits_text(version: str) -> str:
    return f"""# Credits, Sources & Attribution — Darkest Hour: Shattered Dawn (v{version})

This standalone single-subscription distribution of **Darkest Hour: Shattered Dawn** (`至暗时刻：破碎黎明`)
is built upon the 1933 grand-strategy foundation created by the following community projects:

1. **Darkest Hour (HOI4 Total Conversion, v1.1.1.6)**
   - Provides the foundational 1933 scenario, map, states, technology trees, unit equipment definitions, base major focus trees, events, and core UI architecture.
   - Special thanks to the Darkest Hour development team for building and maintaining this remarkable 1933 framework.

2. **Darkest Hour CN (Simplified Chinese Localization, v1.1)**
   - Provides foundational Simplified Chinese localization and Chinese font support for the 1933 base framework.
   - Special thanks to the Darkest Hour CN translation team for making the 1933 scenario accessible to Chinese-speaking players.

3. **Darkest Hour: Shattered Dawn Expansion Layer (v{version})**
   - Adds national and regional focus trees, new country tags, narrative and chained events, decisions, Balance of Power systems, dynamic modifiers, interactive windows, national spirit icons, English and Simplified Chinese text, a player automation suite and the 1938, 1946 and 1950 starts, for HOI4 `{SUPPORTED_VERSION}`.

4. **Design & Thematic Inspiration**
   - **The New Order: Last Days of Europe** and its submod **TNO: Second West Russian War Continued** inspired the postwar setting of the expansion layer: the Cold War between the great blocs, proxy theaters, superpower scoring and the struggle for a reunified Russia.
   - Version 6.9.0 of this mod shipped 1950 focus icons that were modified from pictures in these two mods, and some flags that were nearly identical to theirs. They were replaced with our own artwork in version 7.1.0. A flag may still look alike where both mods show the same historical flag.
   - Some names of organisations, factions and states are the same as in these two mods and are still in use, for example HMMLR and OFN.
   - Neither team made, reviewed or endorsed this mod. If you find anything of yours that we missed, tell us on the Workshop page or on GitHub and we will remove it.

   **设计与题材上的启发**
   - **The New Order: Last Days of Europe** 和它的子模组 **TNO: Second West Russian War Continued** 启发了扩展层的战后设定：各大阵营的冷战、代理战场、超级大国计分，以及俄罗斯重新统一的争夺。
   - 本模组 6.9.0 版的 1950 国策图标里，有一批是用这两个模组的图片修改而成的，还有一些旗帜和它们的几乎一样。这些图从 7.1.0 起已经换成我们自己的作品。两边画的是同一面历史旗帜时，看上去仍可能相像。
   - 部分组织、阵营和势力的名称与这两个模组相同，目前仍在使用，例如 HMMLR 和自由国家组织（OFN）。
   - 这两个团队没有参与制作、审阅或认可本模组。如果发现还有属于你的内容，请在工坊页面或 GitHub 告诉我们，我们会移除。

5. **Artwork**
   - The focus medallions and interface panels of the expansion layer were made for this mod. Most medallions follow the subjects of the Darkest Hour focus icons they replace.
   - The opening film of the 1938 start (pictures, lettering and sound) was made for this mod.
   - `gfx/fonts/DHGE_latin_ext_*` are drawn from Liberation Sans (SIL Open Font License 1.1; the licence is in the same folder).
   - The 1933 base pictures come from Darkest Hour. Some event pictures, decision banners and super-event posters are crops or sepia prints of Darkest Hour or Hearts of Iron IV pictures.
   - Sources of historical photographs, and the pictures whose original source is not known, are listed in `docs/HISTORICAL_PHOTO_CREDITS.txt` in the project's GitHub repository.
   - Samuel Hoare portrait (`gfx/leaders/RBR/P_Samuel_Hoare.dds`, `gfx/interface/ideas/deputies/idea_p20_RBR_Hoare_1950.png`): cropped and toned from a public-domain photograph in the Library of Congress Bain News Service collection (`ggbain.36841`, Wikimedia Commons: `Sir_Samuel_Hoare_GGBain.jpg`).
"""


def load_template_replace_paths(template_path: Path = DESCRIPTOR_TEMPLATE) -> list[str]:
    data = json.loads(template_path.read_text(encoding="utf-8"))
    paths: list[str] = []
    seen: set[str] = set()
    for p in data.get("replace_paths", []):
        norm = str(p).strip().rstrip("/")
        if not norm or norm.lower() in seen:
            continue
        seen.add(norm.lower())
        paths.append(norm)
    assert len(paths) >= 90, f"Expected >=90 replace_path entries in {template_path}, got {len(paths)}"
    return paths


def extract_replace_paths(descriptor_path: Path) -> list[str]:
    if DESCRIPTOR_TEMPLATE.is_file() and descriptor_path.resolve() in (
        DESCRIPTOR_TEMPLATE.resolve(),
        (OUT_MOD / "descriptor.mod").resolve(),
    ):
        return load_template_replace_paths(DESCRIPTOR_TEMPLATE)
    txt = descriptor_path.read_text(encoding="utf-8-sig")
    raw_paths = re.findall(r'^replace_path\s*=\s*"([^"]+)"', txt, re.M)
    paths: list[str] = []
    seen: set[str] = set()
    for p in [*raw_paths, *EXTRA_REPLACE_PATHS]:
        norm = p.strip().rstrip("/")
        if not norm or norm.lower() in seen:
            continue
        seen.add(norm.lower())
        paths.append(norm)
    assert len(paths) >= 90, f"Expected >=90 replace_path entries in {descriptor_path}, got {len(paths)}"
    return paths


def render_standalone_descriptor(
    replace_paths: list[str],
    version: str = VERSION,
    local_path: str | None = None,
    name: str = MOD_NAME,
) -> str:
    lines = [
        f'version="{version}"',
        f'name="{name}"',
        "tags={",
        '\t"Alternative History"',
        '\t"Events"',
        '\t"Gameplay"',
        '\t"Graphics"',
        '\t"Historical"',
        '\t"Ideologies"',
        '\t"Map"',
        '\t"Military"',
        '\t"National Focuses"',
        '\t"Sound"',
        '\t"Technologies"',
        '\t"Translation"',
        "}",
    ]
    for rp in replace_paths:
        lines.append(f'replace_path="{rp}"')
    lines.append(f'supported_version="{SUPPORTED_VERSION}"')
    lines.append('picture="thumbnail.png"')
    if local_path:
        lines.append(f'path="{local_path}"')
    return "\n".join(lines) + "\n"


def build_manifest(
    dh_base: Path = DH_BASE,
    dh_cn: Path = DH_CN,
    mod_dir: Path = MOD_DIR,
) -> tuple[dict[str, tuple[Path, str]], dict[str, int]]:
    """Map normalized relative path -> (source_path, layer_name) with MOD > DH_CN > DH_BASE precedence."""
    manifest: dict[str, tuple[Path, str]] = {}
    layer_counts = {"DH_BASE": 0, "DH_CN": 0, "MOD": 0}
    for layer_name, src_root in [("DH_BASE", dh_base), ("DH_CN", dh_cn), ("MOD", mod_dir)]:
        assert src_root.is_dir(), f"Missing source directory: {src_root}"
        for dirpath, _, filenames in os.walk(src_root):
            dp = Path(dirpath)
            for fn in filenames:
                fp = dp / fn
                rel = fp.relative_to(src_root).as_posix()
                rel_l = rel.lower()
                if rel_l in SKIP_REL or is_stray_root_audit_file(rel_l):
                    continue
                if layer_name != "MOD" and rel_l == "thumbnail.png":
                    continue
                manifest[rel_l] = (fp, layer_name)
    for _, lname in manifest.values():
        layer_counts[lname] += 1
    return manifest, layer_counts


def copy_one(task: tuple[Path, Path, bool]) -> tuple[str, int]:
    src, dst, verify_hash = task
    s_st = src.stat()
    if dst.is_file():
        d_st = dst.stat()
        if d_st.st_size == s_st.st_size and int(d_st.st_mtime) == int(s_st.st_mtime):
            if not verify_hash or sha256_file(src) == sha256_file(dst):
                return ("skipped", s_st.st_size)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return ("copied", s_st.st_size)


def is_prunable_stale_dhge_file(rel_l: str) -> bool:
    """Return True ONLY for DHGE-owned overlay filenames safe to prune when deleted from mod/."""
    fname = rel_l.rsplit("/", 1)[-1]
    return fname.startswith(("dhge_", "zzz_dhge_"))


def is_stray_root_audit_file(rel_l: str) -> bool:
    """Return True for stray root-level audit TSV artifacts that must never ship in a release."""
    return rel_l in STRAY_ROOT_AUDIT_FILES or ("/" not in rel_l and rel_l.endswith(".tsv"))


def build_standalone(
    preserve_base: bool = False,
    version: str = VERSION,
    mod_dir: Path = MOD_DIR,
    out_mod: Path = OUT_MOD,
    out_dotmod: Path = OUT_DOTMOD,
    dh_base: Path = DH_BASE,
    dh_cn: Path = DH_CN,
    receipt_path: Path | None = None,
    source_base: Path | None = None,
    git_info: dict | None = None,
) -> int:
    t0 = time.time()
    assert mod_dir.is_dir(), f"Missing mod directory: {mod_dir}"
    if git_info is None:
        git_info = git_state(mod_dir.resolve().parent)
    print(
        f"[STANDALONE GIT] commit={git_info['commit'] or 'unknown'}, "
        f"dirty={git_info['dirty']} ({len(git_info['dirty_entries'])} entries under mod/ tools/)"
    )

    if source_base is not None:
        assert source_base.is_dir(), f"Missing --source-base directory: {source_base}"
        if source_base.resolve() != out_mod.resolve() and not (out_mod / "descriptor.mod").is_file():
            out_mod.mkdir(parents=True, exist_ok=True)
            seed_tasks: list[tuple[Path, Path, bool]] = []
            for dirpath, _, filenames in os.walk(source_base):
                dp = Path(dirpath)
                for fn in filenames:
                    fp = dp / fn
                    rel = fp.relative_to(source_base).as_posix()
                    rel_l = rel.lower()
                    if is_prunable_stale_dhge_file(rel_l) or is_stray_root_audit_file(rel_l):
                        continue
                    seed_tasks.append((fp, out_mod / rel, False))
            with ThreadPoolExecutor(max_workers=8) as ex:
                list(ex.map(copy_one, seed_tasks))
            print(f"[STANDALONE SEED] Seeded {len(seed_tasks)} base files from {source_base} -> {out_mod}")
        preserve_base = True

    if not preserve_base and (not dh_base.is_dir() or not dh_cn.is_dir()):
        if out_mod.is_dir() and (out_mod / "descriptor.mod").is_file():
            print(
                "[STANDALONE INFO] Workshop DH/DH_CN source directory absent; "
                "auto-enabling --preserve-base against existing standalone base."
            )
            preserve_base = True
        else:
            raise FileNotFoundError(
                f"Neither Workshop DH base ({dh_base}) nor existing standalone base ({out_mod}) is available."
            )

    if preserve_base:
        assert out_mod.is_dir(), f"--preserve-base requires existing standalone directory: {out_mod}"
        if out_mod.resolve() == OUT_MOD.resolve() and DESCRIPTOR_TEMPLATE.is_file():
            replace_paths = load_template_replace_paths(DESCRIPTOR_TEMPLATE)
        else:
            desc_src = (dh_base / "descriptor.mod") if (dh_base / "descriptor.mod").is_file() else (out_mod / "descriptor.mod")
            assert desc_src.is_file(), f"Missing descriptor.mod to extract replace_path entries: {desc_src}"
            replace_paths = extract_replace_paths(desc_src)

        mod_manifest: dict[str, tuple[Path, Path]] = {}
        for dirpath, _, filenames in os.walk(mod_dir):
            dp = Path(dirpath)
            for fn in filenames:
                fp = dp / fn
                rel = fp.relative_to(mod_dir).as_posix()
                rel_l = rel.lower()
                if rel_l in SKIP_REL or is_stray_root_audit_file(rel_l):
                    continue
                mod_manifest[rel_l] = (fp, out_mod / rel)

        for _, dst in mod_manifest.values():
            dst.parent.mkdir(parents=True, exist_ok=True)

        # NEVER rmtree out_mod! Prune stale deleted DHGE_* files + previously synced overlay entries in manifest.
        prev_overlay: set[str] = set()
        manifest_fp = out_mod.parent / ".dhge_build_manifest.json"
        if manifest_fp.is_file():
            try:
                prev_overlay = set(json.loads(manifest_fp.read_text(encoding="utf-8")).get("overlay_files", []))
            except Exception:
                prev_overlay = set()

        pruned = 0
        base_preserved = 0
        for dirpath, _, filenames in os.walk(out_mod):
            dp = Path(dirpath)
            for fn in filenames:
                fp = dp / fn
                rel_l = fp.relative_to(out_mod).as_posix().lower()
                if rel_l in ("descriptor.mod", "credits_and_attribution.md") or rel_l in mod_manifest:
                    continue
                if is_prunable_stale_dhge_file(rel_l) or is_stray_root_audit_file(rel_l) or rel_l in prev_overlay:
                    fp.unlink()
                    pruned += 1
                else:
                    base_preserved += 1

        tasks = [(src, dst, True) for src, dst in mod_manifest.values()]
        copied = 0
        skipped = 0
        with ThreadPoolExecutor(max_workers=8) as ex:
            for status, _ in ex.map(copy_one, tasks):
                if status == "copied":
                    copied += 1
                else:
                    skipped += 1

        manifest_fp.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "version": version,
                    **git_manifest_fields(git_info),
                    "overlay_files": sorted(mod_manifest.keys()),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        layer_counts = {"DH_BASE": base_preserved, "DH_CN": 0, "MOD": len(mod_manifest)}
        all_fs = [p for p in out_mod.rglob("*") if p.is_file()]
        total_files = len(all_fs)
        total_bytes = sum(p.stat().st_size for p in all_fs)
    else:
        replace_paths = (
            load_template_replace_paths(DESCRIPTOR_TEMPLATE)
            if (out_mod.resolve() == OUT_MOD.resolve() and DESCRIPTOR_TEMPLATE.is_file())
            else extract_replace_paths(dh_base / "descriptor.mod")
        )
        manifest, layer_counts = build_manifest(dh_base=dh_base, dh_cn=dh_cn, mod_dir=mod_dir)

        canonical: dict[str, tuple[Path, Path, str]] = {}
        for rel_l, (src_fp, lname) in manifest.items():
            base_root = dh_base if lname == "DH_BASE" else (dh_cn if lname == "DH_CN" else mod_dir)
            rel_case = src_fp.relative_to(base_root).as_posix()
            canonical[rel_l] = (src_fp, out_mod / rel_case, lname)

        out_mod.mkdir(parents=True, exist_ok=True)
        for d in {dst.parent for _, dst, _ in canonical.values()}:
            d.mkdir(parents=True, exist_ok=True)

        pruned = 0
        for dirpath, _, filenames in os.walk(out_mod):
            dp = Path(dirpath)
            for fn in filenames:
                fp = dp / fn
                rel_l = fp.relative_to(out_mod).as_posix().lower()
                if rel_l in ("descriptor.mod", "credits_and_attribution.md"):
                    continue
                if rel_l not in canonical:
                    fp.unlink()
                    pruned += 1

        tasks = [(src, dst, lname == "MOD") for src, dst, lname in canonical.values()]
        copied = 0
        skipped = 0
        total_bytes = 0
        with ThreadPoolExecutor(max_workers=8) as ex:
            for status, sz in ex.map(copy_one, tasks):
                total_bytes += sz
                if status == "copied":
                    copied += 1
                else:
                    skipped += 1
        total_files = len(canonical) + 2

    # Explicitly remove any stray root audit TSV artifacts regardless of build mode
    if out_mod.is_dir():
        for root_fp in sorted(out_mod.iterdir()):
            if root_fp.is_file() and is_stray_root_audit_file(root_fp.name.lower()):
                root_fp.unlink()
                pruned += 1

    # Apply minimal surgical fixes for upstream DH runtime bugs (idempotent)
    upstream_patched = patch_dh_upstream_bugs(out_mod)
    if upstream_patched:
        print(f"[STANDALONE PATCH] Applied {upstream_patched} upstream DH bugfix(es) cleanly.")

    # Write descriptor.mod, CREDITS_AND_ATTRIBUTION.md, and .mod stub
    credits_text = render_credits_text(version)
    desc_text = render_standalone_descriptor(replace_paths, version=version, local_path=None)
    (out_mod / "descriptor.mod").write_text(desc_text, encoding="utf-8", newline="\n")
    (out_mod / "CREDITS_AND_ATTRIBUTION.md").write_text(credits_text.strip() + "\n", encoding="utf-8", newline="\n")
    if out_mod.resolve() == OUT_MOD.resolve():
        (ROOT / "CREDITS_AND_ATTRIBUTION.md").write_text(credits_text.strip() + "\n", encoding="utf-8", newline="\n")

    out_dotmod.parent.mkdir(parents=True, exist_ok=True)
    dotmod_text = render_standalone_descriptor(
        replace_paths,
        version=version,
        local_path=out_mod.as_posix(),
        name=LOCAL_STUB_NAME,
    )
    out_dotmod.write_text(dotmod_text, encoding="utf-8", newline="\n")

    dt = time.time() - t0
    mode_lbl = "PRESERVE-BASE" if preserve_base else "FULL-MERGE"
    print(
        f"[STANDALONE BUILD:{mode_lbl}] version={version}, files={total_files} "
        f"(BASE_PRESERVED/DH={layer_counts['DH_BASE']}, DH_CN={layer_counts['DH_CN']}, MOD={layer_counts['MOD']}), "
        f"copied={copied}, skipped={skipped}, pruned={pruned}, size={total_bytes / 1e6:.1f} MB, elapsed={dt:.1f}s"
    )
    return verify_standalone(
        replace_paths=replace_paths,
        layer_counts=layer_counts,
        total_files=total_files,
        total_bytes=total_bytes,
        version=version,
        mod_dir=mod_dir,
        out_mod=out_mod,
        out_dotmod=out_dotmod,
        dh_base=dh_base,
        receipt_path=receipt_path,
        preserve_base=preserve_base,
        git_info=git_info,
    )


def load_vanilla_zero_stubs(stubs_path: Path = ZERO_STUBS_JSON) -> list[str]:
    if not stubs_path.is_file():
        return []
    return list(json.loads(stubs_path.read_text(encoding="utf-8")).get("stubs", []))


def patch_dh_upstream_bugs(out_mod: Path) -> int:
    """v5.0.0 Zero-Patch Standalone: materialize declared 0-byte vanilla isolation stubs (0 base_patches!)."""
    out_mod = Path(out_mod)
    if not out_mod.is_dir():
        return 0
    created = 0
    for rel in load_vanilla_zero_stubs():
        dst = out_mod / rel
        if not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"")
            created += 1
    return created


def verify_standalone(
    replace_paths: list[str] | None = None,
    layer_counts: dict[str, int] | None = None,
    total_files: int | None = None,
    total_bytes: int | None = None,
    version: str = VERSION,
    mod_dir: Path = MOD_DIR,
    out_mod: Path = OUT_MOD,
    out_dotmod: Path = OUT_DOTMOD,
    dh_base: Path = DH_BASE,
    receipt_path: Path | None = None,
    preserve_base: bool = False,
    write_receipt: bool = True,
    git_info: dict | None = None,
) -> int:
    errors: list[str] = []
    desc_fp = out_mod / "descriptor.mod"
    if replace_paths is None:
        if out_mod.resolve() == OUT_MOD.resolve() and DESCRIPTOR_TEMPLATE.is_file():
            replace_paths = load_template_replace_paths(DESCRIPTOR_TEMPLATE)
        else:
            desc_src = (dh_base / "descriptor.mod") if (dh_base / "descriptor.mod").is_file() else desc_fp
            if desc_src.is_file():
                replace_paths = extract_replace_paths(desc_src)
            else:
                errors.append(f"Missing descriptor.mod to verify replace_path entries: {desc_src}")
                replace_paths = []

    if not desc_fp.is_file():
        errors.append("Missing standalone descriptor.mod")
    else:
        dtxt = desc_fp.read_text(encoding="utf-8")
        if "dependencies" in dtxt.lower():
            errors.append("Standalone descriptor.mod MUST NOT contain dependencies")
        if f'version="{version}"' not in dtxt:
            errors.append(f'Standalone descriptor.mod version mismatch (expected version="{version}")')
        if f'name="{MOD_NAME}"' not in dtxt:
            errors.append("Standalone descriptor.mod name mismatch")
        if f'supported_version="{SUPPORTED_VERSION}"' not in dtxt:
            errors.append("Standalone descriptor.mod supported_version mismatch")
        found_rps = re.findall(r'^replace_path\s*=\s*"([^"]+)"', dtxt, re.M)
        if len(found_rps) != len(replace_paths):
            errors.append(f"replace_path count mismatch: {len(found_rps)} vs {len(replace_paths)}")
        found_rps_l = {rp.lower() for rp in found_rps}
        for extra in EXTRA_REPLACE_PATHS:
            if extra.lower() not in found_rps_l:
                errors.append(f'Missing required standalone replace_path="{extra}" in descriptor.mod')

    if not out_dotmod.is_file():
        errors.append(f"Missing standalone launcher stub: {out_dotmod}")
    else:
        stub_name = descriptor_name(out_dotmod.read_text(encoding="utf-8-sig"))
        if stub_name is None:
            errors.append(f"Standalone launcher stub has no name=: {out_dotmod}")
        elif stub_name.strip().casefold() == MOD_NAME.casefold():
            errors.append(
                f'Standalone launcher stub {out_dotmod.name} is named "{stub_name}", the same as the Workshop item; '
                f'HOI4 keys mods by name and would drop one of them (expected name="{LOCAL_STUB_NAME}")'
            )

    # Verify EVERY file from mod/ matches SHA-256 byte-for-byte in out_mod (parallel ThreadPoolExecutor)
    mod_items = [
        (src, out_mod / src.relative_to(mod_dir).as_posix(), src.relative_to(mod_dir).as_posix())
        for src in sorted(mod_dir.rglob("*"))
        if src.is_file()
        and src.relative_to(mod_dir).as_posix().lower() != "descriptor.mod"
        and not is_stray_root_audit_file(src.relative_to(mod_dir).as_posix().lower())
    ]

    def _verify_one(item: tuple[Path, Path, str]) -> str | None:
        src, dst, rel = item
        if not dst.is_file():
            return f"Missing overlay file in standalone: {rel}"
        if sha256_file(src) != sha256_file(dst):
            return f"SHA-256 mismatch in standalone: {rel}"
        return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for err in ex.map(_verify_one, mod_items):
            if err:
                errors.append(err)
    mod_checked = len(mod_items)

    # Verify zero third-party mod strings in standalone descriptor or CREDITS_AND_ATTRIBUTION.md
    for chk_fp in (desc_fp, out_mod / "CREDITS_AND_ATTRIBUTION.md"):
        # The credits name one submod by its full title; any other mention is still an error.
        chk_txt = chk_fp.read_text(encoding="utf-8").replace("**TNO: Second West Russian War Continued**", "") if chk_fp.is_file() else ""
        if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b)", chk_txt, re.I):
            errors.append(f"Third-party mod reference leaked into {chk_fp.name}")

    if (out_mod / "common/bookmarks/DHGE_1933_expanded.txt").exists():
        errors.append("Stale dual-bookmark common/bookmarks/DHGE_1933_expanded.txt still exists in standalone!")

    if out_mod.is_dir():
        for root_fp in sorted(out_mod.iterdir()):
            if root_fp.is_file() and is_stray_root_audit_file(root_fp.name.lower()):
                errors.append(f"Stray root audit artifact present in standalone: {root_fp.name}")

    # Verify 0 base_patches remain and declared vanilla zero-byte stubs exist (real repo builds)
    if mod_dir.resolve() == MOD_DIR.resolve():
        for rel in load_vanilla_zero_stubs():
            dst = out_mod / rel
            if not dst.is_file():
                errors.append(f"Missing vanilla zero-byte stub in standalone: {rel}")

    if total_files is None or total_bytes is None:
        all_fs = [p for p in out_mod.rglob("*") if p.is_file()]
        total_files = len(all_fs)
        total_bytes = sum(p.stat().st_size for p in all_fs)

    # Steam Workshop 1.99 GB (1,990 MB) soft ceiling budget guard
    total_mb = total_bytes / 1_000_000.0
    if total_mb > 1980.0:
        errors.append(f"Standalone package size {total_mb:.2f} MB exceeds 1,980.00 MB hard budget cap (1.99 GB soft ceiling)")
    elif total_mb > 1920.0:
        print(f"[STANDALONE VERIFY] WARN: package size {total_mb:.2f} MB > 1,920.00 MB soft warning threshold (headroom {1990.0 - total_mb:.2f} MB)")

    if errors:
        print("[STANDALONE VERIFY] FAIL:")
        for e in errors[:30]:
            print("  -", e)
        return 1

    if not write_receipt:
        print(f"[STANDALONE VERIFY] PASS (version={version}, overlay_sha256_checked={mod_checked}, replace_paths={len(replace_paths)}, size={total_mb:.2f} MB, headroom={1990.0 - total_mb:+.2f} MB, dependencies=0)")
        return 0

    key_files = [
        ("descriptor.mod", out_mod / "descriptor.mod"),
        (out_dotmod.name, out_dotmod),
        ("thumbnail.png", out_mod / "thumbnail.png"),
        ("common/bookmarks/1933.txt", out_mod / "common/bookmarks/1933.txt"),
        ("common/national_focus/DHGE_gsu_focus.txt", out_mod / "common/national_focus/DHGE_gsu_focus.txt"),
        ("common/national_focus/DHGE_man_focus.txt", out_mod / "common/national_focus/DHGE_man_focus.txt"),
        ("common/national_focus/DHGE_aus_focus.txt", out_mod / "common/national_focus/DHGE_aus_focus.txt"),
        ("common/national_focus/DHGE_cze_focus.txt", out_mod / "common/national_focus/DHGE_cze_focus.txt"),
        ("common/on_actions/DHGE_dmz_engine_on_actions.txt", out_mod / "common/on_actions/DHGE_dmz_engine_on_actions.txt"),
        ("events/PRC_events.txt", out_mod / "events/PRC_events.txt"),
        ("common/ai_strategy_plans/GER.txt", out_mod / "common/ai_strategy_plans/GER.txt"),
    ]
    rows = [f"| `{label}` | {fp.stat().st_size:,} | `{sha256_file(fp)}` |" for label, fp in key_files if fp.is_file()]
    lc = layer_counts or {"DH_BASE": 0, "DH_CN": 0, "MOD": mod_checked}
    mode_desc = "保留既有底层增量同步（`--preserve-base`）" if preserve_base else "三层完整合并"
    target_receipt = receipt_path or receipt_path_for(version)
    if git_info is None:
        git_info = git_state(mod_dir.resolve().parent)

    receipt = f"""# Darkest Hour: Shattered Dawn v{version} 独立单订阅打包回执

- **打包时间**：{time.strftime("%Y-%m-%d %H:%M:%S")}
- **打包模式**：{mode_desc}
{git_receipt_line(git_info)}
- **输出目录**：`{out_mod}`
- **本地单模组启动描述文件**：`{out_dotmod}`（启动器显示名 `{LOCAL_STUB_NAME}`，与创意工坊版 `{MOD_NAME}` 区分）
- **版本与适配**：`version="{version}"` / `supported_version="{SUPPORTED_VERSION}"`
- **依赖项 (`dependencies`)**：**无（0 依赖，玩家仅需订阅这一个模组即可独立运行）**
- **继承的 `replace_path` 数量**：`{len(replace_paths)}` 项（与原版完全隔离）
- **合并总文件数**：`{total_files:,}` 个文件（总大小 `{total_bytes / 1e6:.1f} MB`）
  - 底层基础与中文层文件数：`{lc['DH_BASE'] + lc['DH_CN']:,}` 个文件
  - `Shattered Dawn` 独立内容覆写层（逐文件 SHA-256 校验通过）：`{mod_checked:,}` 个文件
- **隔离安全性**：全部使用真实独立文件复制（禁止硬链接回 Steam Workshop 目录），源目录零修改。

## 关键产物 SHA-256 核对表

| 文件 | 大小 (Bytes) | SHA-256 |
| :--- | ---: | :--- |
{chr(10).join(rows)}

## 实机验收状态

- **离线构建与逐文件 SHA-256 核对**：PASS（`errors=0`）
- **HOI4 实机单模组独立启动验证**：**尚未在游戏内运行**（待在 HOI4 客户端中单独挂载 `{out_dotmod}` 执行实机冷启动验证）
"""
    target_receipt.parent.mkdir(parents=True, exist_ok=True)
    target_receipt.write_text(receipt, encoding="utf-8", newline="\n")
    print(f"[STANDALONE VERIFY] PASS (version={version}, overlay_sha256_checked={mod_checked}, replace_paths={len(replace_paths)}, dependencies=0)")
    print(f"[RECEIPT] {target_receipt}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build and verify standalone single-subscription Shattered Dawn package.")
    ap.add_argument("--verify-only", action="store_true", help="Verify existing standalone release without recopying")
    ap.add_argument("--preserve-base", action="store_true", help="Preserve existing non-DHGE base files in release_standalone/ShatteredDawn and sync mod/ overlay")
    ap.add_argument("--version", default=VERSION, help=f"Release version string (default: {VERSION})")
    ap.add_argument("--source-base", type=Path, default=None, help="Read-only base snapshot to seed --out-mod if empty")
    ap.add_argument("--out-mod", type=Path, default=OUT_MOD, help=f"Target standalone mod folder (default: {OUT_MOD})")
    ap.add_argument("--out-dotmod", type=Path, default=OUT_DOTMOD, help=f"Target .mod launcher stub (default: {OUT_DOTMOD})")
    ap.add_argument(
        "--release",
        action="store_true",
        help="Release build: refuse to build unless --version is the central version, every version site agrees "
        "with it, and 'git status --porcelain -- mod tools' is empty",
    )
    args = ap.parse_args(argv)
    if args.release and args.verify_only:
        ap.error("--release gates a build; it cannot be combined with --verify-only")
    git_info = None
    if args.release:
        problems = release_version_problems(args.version, ROOT)
        if problems:
            shown = "\n  ".join(problems)
            print(f"[STANDALONE RELEASE] REFUSED: version check failed:\n  {shown}", file=sys.stderr)
            return 2
        ok, msg, git_info = release_preflight(ROOT)
        if not ok:
            print(f"[STANDALONE RELEASE] REFUSED: {msg}", file=sys.stderr)
            return 2
        print(f"[STANDALONE RELEASE] {msg}")
    if args.verify_only:
        rc = verify_standalone(version=args.version, out_mod=args.out_mod, out_dotmod=args.out_dotmod, write_receipt=False)
        # Printed after the verdict so it is the last line a reader sees.
        warning = manifest_dirty_warning(args.out_mod.parent / BUILD_MANIFEST.name)
        if warning:
            print(warning)
        return rc
    return build_standalone(
        preserve_base=args.preserve_base,
        version=args.version,
        out_mod=args.out_mod,
        out_dotmod=args.out_dotmod,
        source_base=args.source_base,
        git_info=git_info,
    )


if __name__ == "__main__":
    raise SystemExit(main())
