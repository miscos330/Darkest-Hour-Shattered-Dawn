"""v6.3.0 infra: central version, bump script, public country count, git-stamped builds, generator --check.

Run: python -X utf8 tools/test_v630_infra_tools.py
Uses temporary directories for everything that writes; the real mod/, docs/ and release_standalone/
are only read.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bump_version  # noqa: E402
from _paths import skip_unless_worktree_eol  # noqa: E402
import dhge_version  # noqa: E402
from dhge_version import VERSION, VERSION_SITES  # noqa: E402

GENERATORS = (
    "build_1950_bookmark",
    "generate_global_puppets",
    "build_v540_content",
    "build_v550_act3",
    "build_v600_finale",
    "graduate_v600_all_focuses",
    "build_start1938_ledger",
)


def _tree_hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _git_available() -> bool:
    try:
        return subprocess.run(["git", "--version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {out.stderr}")
    return out.stdout.strip()


def _init_repo(repo: Path) -> None:
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "test")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "commit.gpgsign", "false")


class TestCentralVersion(unittest.TestCase):
    def test_version_is_semver(self) -> None:
        self.assertEqual(len(dhge_version.parse_version(VERSION)), 3)
        self.assertEqual(dhge_version.version_tag(), f"v{VERSION}")
        with self.assertRaises(ValueError):
            dhge_version.parse_version("v6.2")

    def test_every_version_site_matches(self) -> None:
        """descriptor, tag_registry, both menu banners and the credits heading all carry dhge_version.VERSION."""
        self.assertEqual(dhge_version.version_site_mismatches(ROOT), [])
        reg = json.loads((TOOLS / "tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{VERSION}")
        self.assertRegex((ROOT / "mod/descriptor.mod").read_text(encoding="utf-8"), rf'(?m)^version="{re.escape(VERSION)}"$')
        credits = (ROOT / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{VERSION}`)", credits)

    def test_all_menu_banner_ymls_are_version_sites(self) -> None:
        ymls = dhge_version.menu_version_ymls(ROOT)
        self.assertEqual(len(ymls), 2)
        site_rels = {s.rel for s in VERSION_SITES}
        for fp in ymls:
            rel = fp.relative_to(ROOT).as_posix()
            self.assertIn(rel, site_rels)
            self.assertRegex(fp.read_text(encoding="utf-8-sig"), rf'DHGE_MENU_VERSION:\d*\s*"[^"\n]*v{re.escape(VERSION)}"')

    def test_tools_import_the_central_version(self) -> None:
        import build_companion_submods
        import build_standalone_release
        import ci_public_lint

        self.assertIs(build_standalone_release.VERSION, dhge_version.VERSION)
        self.assertIs(build_companion_submods.VERSION, dhge_version.VERSION)
        self.assertIs(ci_public_lint.VERSION, dhge_version.VERSION)

    def test_no_hardcoded_current_version_left(self) -> None:
        literal = re.compile(r"""["'`]v?""" + re.escape(VERSION) + r"""["'`]""")
        for name in ("build_standalone_release.py", "build_companion_submods.py", "ci_public_lint.py", "test_tools.py"):
            src = (TOOLS / name).read_text(encoding="utf-8")
            self.assertIsNone(literal.search(src), f"{name} still hardcodes {VERSION}")
            self.assertNotIn(f"v{VERSION}", src.replace("v{DHGE_VERSION}", ""), name)


class TestBumpVersion(unittest.TestCase):
    def _copy_sites(self, dst: Path) -> None:
        for site in VERSION_SITES:
            (dst / site.rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / site.rel, dst / site.rel)

    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = bump_version.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_bump_rewrites_every_site_and_keeps_bytes_otherwise(self) -> None:
        maj, mnr, pat = dhge_version.parse_version(VERSION)
        new = f"{maj}.{mnr + 1}.0"
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            before = {s.rel: (tmp / s.rel).read_bytes() for s in VERSION_SITES}
            rc, out, err = self._run([new, "--root", str(tmp)])
            self.assertEqual(rc, 0, err)
            self.assertEqual(dhge_version.version_site_mismatches(tmp, new), [])
            for site in VERSION_SITES:
                old_b, new_b = before[site.rel], (tmp / site.rel).read_bytes()
                self.assertEqual(old_b.startswith(b"\xef\xbb\xbf"), new_b.startswith(b"\xef\xbb\xbf"), site.rel)
                self.assertEqual(b"\r\n" in old_b, b"\r\n" in new_b, site.rel)
                if site.rel == bump_version.CREDITS_REL:
                    continue
                # Exactly one line changed, and only the version inside it.
                ol, nl_ = old_b.splitlines(), new_b.splitlines()
                self.assertEqual(len(ol), len(nl_), site.rel)
                changed = [(a, b) for a, b in zip(ol, nl_) if a != b]
                self.assertEqual(len(changed), 1, site.rel)
                self.assertEqual(changed[0][0].replace(VERSION.encode(), new.encode()), changed[0][1], site.rel)
            self.assertIn('supported_version="1.20.*"', (tmp / "mod/descriptor.mod").read_text(encoding="utf-8"))
            credits = (tmp / bump_version.CREDITS_REL).read_text(encoding="utf-8")
            self.assertIn(f"## Current Release Status (`v{new}`)\n- Release `v{new}`: FILL", credits)
            self.assertIn(f"### Release Status (`v{VERSION}`)", credits)
            self.assertEqual(credits.count("## Current Release Status"), 1)
            self.assertIn(before[bump_version.CREDITS_REL].decode("utf-8").split("## Current Release Status", 1)[1].split("\n", 1)[1], credits)
            self.assertIn("reminder", out)

            # A second bump to the same version is refused and changes nothing.
            snap = _tree_hashes(tmp)
            rc2, _, err2 = self._run([new, "--root", str(tmp)])
            self.assertEqual(rc2, 2)
            self.assertIn("must be greater", err2)
            self.assertEqual(_tree_hashes(tmp), snap)

    def test_credits_note_option(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            rc, _, err = self._run(["99.0.0", "--root", str(tmp), "--credits-note", "Release `v99.0.0` adds **`0`** new historical photographs."])
            self.assertEqual(rc, 0, err)
            credits = (tmp / bump_version.CREDITS_REL).read_text(encoding="utf-8")
            self.assertIn("## Current Release Status (`v99.0.0`)\n- Release `v99.0.0` adds **`0`** new historical photographs.\n\n### Release Status", credits)
            self.assertNotIn("FILL", credits.split("### Release Status", 1)[0])

    def test_dry_run_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            snap = _tree_hashes(tmp)
            rc, out, _ = self._run(["99.0.0", "--root", str(tmp), "--dry-run"])
            self.assertEqual(rc, 0)
            self.assertIn("dry run", out)
            self.assertEqual(_tree_hashes(tmp), snap)

            for bad in ("6.3", "v6.3.0", "0.0.1"):
                rc, _, _ = self._run([bad, "--root", str(tmp)])
                self.assertEqual(rc, 2, bad)
            self.assertEqual(_tree_hashes(tmp), snap)

            # One site missing -> nothing at all is written.
            (tmp / "tools/tag_registry.json").unlink()
            snap = _tree_hashes(tmp)
            rc, _, err = self._run(["99.0.0", "--root", str(tmp)])
            self.assertEqual(rc, 2)
            self.assertIn("tools/tag_registry.json", err)
            self.assertEqual(_tree_hashes(tmp), snap)

    def test_public_lint_catches_a_leftover_fill_placeholder(self) -> None:
        import ci_public_lint

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            credits = tmp / bump_version.CREDITS_REL
            errors: list[str] = []
            self.assertEqual(ci_public_lint.check_fill_placeholders(errors, [credits]), 1)
            self.assertEqual(errors, [], "the committed credits ledger must not carry the placeholder")

            rc, _, err = self._run(["99.0.0", "--root", str(tmp)])
            self.assertEqual(rc, 0, err)
            errors = []
            ci_public_lint.check_fill_placeholders(errors, [credits])
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("[fill-placeholder]", errors[0])
            self.assertIn("Release `v99.0.0`: FILL in the number", errors[0])

            # Filling the sentence in clears it; ordinary uses of the word are not flagged.
            text = credits.read_text(encoding="utf-8").replace(bump_version.default_credits_note("99.0.0"), "Release `v99.0.0` adds **`3`** new historical photographs.")
            text += "\nFILL: offsets are dumped live.\nThe FILL in step 3 is the paint bucket.\nRelease `v99.0.0`: FILL later\n"
            credits.write_text(text, encoding="utf-8")
            errors = []
            ci_public_lint.check_fill_placeholders(errors, [credits])
            self.assertEqual(errors, [])

        # The real public docs and the real credits ledger are clean.
        errors = []
        self.assertGreater(ci_public_lint.check_fill_placeholders(errors), 1)
        self.assertEqual(errors, [])

        # By default the lint scans the credits ledger and the public doc folders.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            self.assertEqual(self._run(["99.0.0", "--root", str(tmp)])[0], 0)
            (tmp / "docs/workshop").mkdir(parents=True)
            (tmp / "docs/workshop/notes.txt").write_text(bump_version.default_credits_note("99.0.0") + "\n", encoding="utf-8")
            errors = []
            with mock.patch.object(ci_public_lint, "ROOT", tmp):
                ci_public_lint.check_fill_placeholders(errors)
            self.assertEqual(len(errors), 2, errors)
            self.assertTrue(errors[0].startswith("[fill-placeholder] docs/workshop/notes.txt:1:"), errors)
            self.assertTrue(errors[1].startswith(f"[fill-placeholder] {bump_version.CREDITS_REL}:"), errors)

    def test_disagreeing_sites_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._copy_sites(tmp)
            desc = tmp / "mod/descriptor.mod"
            desc.write_bytes(desc.read_bytes().replace(f'version="{VERSION}"'.encode(), b'version="0.0.9"', 1))
            snap = _tree_hashes(tmp)
            rc, _, err = self._run(["99.0.0", "--root", str(tmp)])
            self.assertEqual(rc, 2)
            self.assertIn("disagree", err)
            self.assertEqual(_tree_hashes(tmp), snap)


class TestPublicCountryCount(unittest.TestCase):
    def test_count_comes_from_puppet_registry(self) -> None:
        import ci_public_lint
        import generate_global_puppets

        errors: list[str] = []
        n = ci_public_lint.release_country_count(errors)
        public = ci_public_lint.public_country_count(errors)
        self.assertEqual(errors, [])
        pup = json.loads((TOOLS / "puppet_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(n, len(pup["tags"]))
        self.assertEqual(n, pup["stats"]["real_static_tags"])
        # The countries with release decisions are tag_registry's active statics minus the event-only China guerrilla HQs.
        statics = json.loads((TOOLS / "tag_registry.json").read_text(encoding="utf-8"))["static_tags"]
        active = {t for t, v in statics.items() if v.get("status") == "active"}
        event_only = set(generate_global_puppets.EVENT_ONLY_TAGS)
        self.assertTrue(event_only <= active)
        self.assertEqual(n, len(active - event_only))
        self.assertEqual(set(pup["tags"]), active - event_only)
        # The public figure adds the named TAGs of the 1950 start.
        new = [t for tags in ci_public_lint.start_1950_tags().values() for t in tags]
        self.assertEqual(len(new), 43)
        self.assertEqual(len(set(new)), 43)
        self.assertFalse(set(new) & set(statics))
        self.assertEqual(public, n + 43)

    def test_dashboard_hint_describes_the_path_guides(self) -> None:
        # Path Guides (26 tabs) tells how to enter the paths of the great powers and of regional groups; it
        # does not list unlock conditions for every nation, so the hint must not promise that or quote a count.
        def loc(fp: Path, key: str) -> str:
            m = re.search(rf'(?m)^\s*{key}:\d*\s*"([^"\r\n]*)"', fp.read_text(encoding="utf-8-sig"))
            self.assertIsNotNone(m, f"{fp.name}: {key}")
            assert m is not None
            return m.group(1)

        expect = {
            "english": "click '{btn}' above to see how to enter the paths of the major powers and the main regions.",
            "simp_chinese": "点击上方「{btn}」可查看各大国和主要地区的路线进入方式。",
        }
        banned = {"english": ("unlock conditions", " all ", "nations"), "simp_chinese": ("解锁条件", "全部", "国解锁")}
        ymls = list(dhge_version.menu_version_ymls(ROOT))
        self.assertEqual(sorted(fp.parent.name for fp in ymls), sorted(expect))
        for fp in ymls:
            lang = fp.parent.name
            with self.subTest(lang=lang):
                hint = loc(fp, "DHGE_DASH_WORLD_HINT")
                btn = loc(ROOT / "mod" / "localisation" / lang / f"DHGE_phase_b_l_{lang}.yml", "DHGE_DASH_GUIDES_BTN")
                self.assertTrue(hint.endswith(expect[lang].format(btn=btn)), hint)
                self.assertIsNone(re.search(r"\d", hint), hint)
                for word in banned[lang]:
                    self.assertNotIn(word, hint)

    def test_doc_drift_guard_uses_data(self) -> None:
        import ci_public_lint

        errors: list[str] = []
        ci_public_lint.check_doc_metric_drift(errors)
        self.assertEqual(errors, [])
        n = ci_public_lint.public_country_count([])
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            docs = {
                "README.md": f"v{VERSION} **{n}**",
                "README_EN.md": f"v{VERSION}0 {n}",  # wrong version (prefix match only)
                "docs/wiki/Home.md": f"(v{VERSION}) 1,{n}",  # count only as part of a bigger number
                "docs/workshop/STEAM_WORKSHOP_CN.bbcode": f"v{VERSION}. [b]{n}[/b]",
            }
            for rel, txt in docs.items():
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                (tmp / rel).write_text(txt, encoding="utf-8")
            with mock.patch.object(ci_public_lint, "ROOT", tmp):
                errs: list[str] = []
                ci_public_lint.check_doc_metric_drift(errs)
        joined = "\n".join(errs)
        self.assertNotIn("README.md:", joined.replace("README_EN.md", ""))
        self.assertIn(f"README_EN.md: missing current version marker 'v{VERSION}'", joined)
        self.assertIn(f"docs/wiki/Home.md: missing current country count '{n}'", joined)
        self.assertNotIn("STEAM_WORKSHOP_CN.bbcode: missing current", joined)
        self.assertIn("missing docs/workshop/STEAM_WORKSHOP_EN.bbcode", joined)

    def test_workshop_length_rule_is_one_number(self) -> None:
        import ci_public_lint

        limit = ci_public_lint.WORKSHOP_TEXT_MAX_BYTES
        self.assertEqual(ci_public_lint.uploaded_size("中\n".encode("utf-8")), 5)
        self.assertEqual(ci_public_lint.uploaded_size("中\r\n".encode("utf-8")), 5)
        checklist = (ROOT / "docs/workshop/STEAM_RELEASE_CHECKLIST.md").read_text(encoding="utf-8")
        rule = [ln for ln in checklist.splitlines() if "STEAM_WORKSHOP_CN.bbcode" in ln and "字节" in ln]
        self.assertEqual(len(rule), 1)
        self.assertIn(f"各不超过 {limit:,} 字节", rule[0])
        errors: list[str] = []
        self.assertGreaterEqual(ci_public_lint.check_workshop_texts(errors), 2)
        self.assertEqual(errors, [])
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "docs/workshop").mkdir(parents=True)
            (tmp / "docs/workshop/fits.bbcode").write_bytes(b"x" * (limit - 2) + b"\n")
            (tmp / "docs/workshop/long.bbcode").write_bytes(b"x" * (limit - 1) + b"\n")
            (tmp / "docs/workshop/tick.bbcode").write_bytes(b"`x`")
            with mock.patch.object(ci_public_lint, "ROOT", tmp):
                ci_public_lint.check_workshop_texts(errors)
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("long.bbcode", errors[0])
        self.assertIn("tick.bbcode", errors[1])

    def test_credits_figures(self) -> None:
        import build_standalone_release
        import ci_public_lint

        errors: list[str] = []
        ci_public_lint.check_credits_figures(errors)
        self.assertEqual(errors, [])
        stats = build_standalone_release.collect_live_mod_stats(ROOT / "mod")
        self.assertEqual(stats["loc_en"], stats["loc_cn"])
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fp = tmp / ci_public_lint.MOD_CREDITS_REL
            with mock.patch.object(ci_public_lint, "ROOT", tmp):
                # What the next build writes passes as well.
                good = build_standalone_release.render_credits_text(VERSION)
                fp.write_text(good, encoding="utf-8")
                ci_public_lint.check_credits_figures(errors)
                self.assertEqual(errors, [])
                # The credits of a build name the release; the text itself has no counted figures.
                fp.write_text(good.replace("new country tags", "`130` static expansion TAGs", 1), encoding="utf-8")
                ci_public_lint.check_credits_figures(errors)
                self.assertEqual(len(errors), 1, errors)
                fp.write_text(build_standalone_release.render_credits_text("0.0.1"), encoding="utf-8")
                ci_public_lint.check_credits_figures(errors)
        self.assertEqual(len(errors), 3, errors)

    def test_registry_inconsistency_is_reported(self) -> None:
        import ci_public_lint

        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "puppet_registry.json"
            fp.write_text(json.dumps({"stats": {"real_static_tags": 3}, "tags": {"AAA": {}, "BBB": {}}}), encoding="utf-8")
            errs: list[str] = []
            self.assertEqual(ci_public_lint.release_country_count(errs, fp), 2)
            self.assertTrue(any("real_static_tags=3" in e for e in errs), errs)
            errs = []
            self.assertIsNone(ci_public_lint.release_country_count(errs, Path(td) / "absent.json"))
            self.assertTrue(errs)


@unittest.skipUnless(_git_available(), "git not available")
class TestGitStampedBuild(unittest.TestCase):
    def setUp(self) -> None:
        import build_standalone_release as bsr

        self.bsr = bsr
        self._td = tempfile.TemporaryDirectory()
        self.repo = Path(self._td.name) / "repo"
        self.repo.mkdir()
        _init_repo(self.repo)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _seed_fixture(self, version_sites: bool = True) -> None:
        """Same shape as test_tools' preserve-base fixture: an existing standalone base plus a small mod/.

        With version_sites the real release-version sites (descriptor, tag registry, menu banners, credits
        heading, dhge_version.py) are copied in too, so the --release version gate sees an agreeing repo.
        """
        repo = self.repo
        out_mod = repo / "release_standalone" / "ShatteredDawn"
        (out_mod / "common" / "country_tags").mkdir(parents=True)
        rps = "\n".join(f'replace_path="path_{i}"' for i in range(95))
        (out_mod / "descriptor.mod").write_text(
            f'version="1.0.0"\nname="Darkest Hour: Shattered Dawn"\n{rps}\nsupported_version="1.20.*"\npicture="thumbnail.png"\n',
            encoding="utf-8",
        )
        (out_mod / "common" / "country_tags" / "00_countries.txt").write_text('CHI = "countries/China.txt"\n', encoding="utf-8")
        mod = repo / "mod"
        (mod / "common" / "national_focus").mkdir(parents=True)
        (mod / "common" / "national_focus" / "DHGE_gsu_focus.txt").write_text(
            "focus_tree = {\n\tid = DHGE_gsu\n\tfocus = { id = DHGE_gsu_1 }\n}\n", encoding="utf-8"
        )
        (mod / "thumbnail.png").write_bytes(b"PNGFAKE")
        (mod / "descriptor.mod").write_text('version="1.1.0"\n', encoding="utf-8")
        (repo / "tools").mkdir()
        (repo / "tools" / "x.py").write_text("X = 1\n", encoding="utf-8")
        (repo / ".gitignore").write_text("release_standalone/\nreceipt.md\n", encoding="utf-8")
        if version_sites:
            for site in VERSION_SITES:
                (repo / site.rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / site.rel, repo / site.rel)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "fixture")

    def _build(self, **kw) -> int:
        repo = self.repo
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = self.bsr.build_standalone(
                preserve_base=True,
                version="1.1.0",
                mod_dir=repo / "mod",
                out_mod=repo / "release_standalone" / "ShatteredDawn",
                out_dotmod=repo / "release_standalone" / "dhge_standalone.mod",
                dh_base=repo / "absent_dh",
                dh_cn=repo / "absent_cn",
                receipt_path=repo / "receipt.md",
                **kw,
            )
        self.build_log = out.getvalue()
        return rc

    def _manifest(self) -> dict:
        return json.loads((self.repo / "release_standalone" / ".dhge_build_manifest.json").read_text(encoding="utf-8"))

    def test_git_state_scope_and_dirty(self) -> None:
        self._seed_fixture()
        head = _git(self.repo, "rev-parse", "HEAD")
        st = self.bsr.git_state(self.repo)
        self.assertEqual((st["commit"], st["dirty"], st["dirty_entries"], st["error"]), (head, False, [], None))
        (self.repo / "notes.txt").write_text("outside scope\n", encoding="utf-8")
        self.assertFalse(self.bsr.git_state(self.repo)["dirty"])
        (self.repo / "tools" / "new_tool.py").write_text("Y = 2\n", encoding="utf-8")
        st = self.bsr.git_state(self.repo)
        self.assertTrue(st["dirty"])
        self.assertTrue(any("tools/new_tool.py" in e for e in st["dirty_entries"]), st)
        ok, msg, _ = self.bsr.release_preflight(self.repo)
        self.assertFalse(ok)
        self.assertIn("tools/new_tool.py", msg)

    def test_git_state_outside_a_repository(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = self.bsr.git_state(Path(td))
            self.assertIsNone(st["commit"])
            self.assertIsNone(st["dirty"])
            self.assertTrue(st["error"])
            ok, msg, _ = self.bsr.release_preflight(Path(td))
            self.assertFalse(ok)
            self.assertIn("cannot read git state", msg)
            self.assertIn("无法读取", self.bsr.git_receipt_line(st))

    def test_build_records_commit_and_dirty_flag(self) -> None:
        self._seed_fixture()
        head = _git(self.repo, "rev-parse", "HEAD")
        self.assertEqual(self._build(), 0, self.build_log)
        man = self._manifest()
        self.assertEqual((man["git_commit"], man["git_dirty"], man["git_dirty_count"]), (head, False, 0))
        self.assertEqual(man["git_dirty_scope"], ["mod", "tools"])
        self.assertIn("common/national_focus/dhge_gsu_focus.txt", man["overlay_files"])
        receipt = (self.repo / "receipt.md").read_text(encoding="utf-8")
        self.assertIn(f"- **源码提交**：`{head}`（`mod/`、`tools/` 无未提交改动）", receipt)
        self.assertIn(f"[STANDALONE GIT] commit={head}, dirty=False", self.build_log)

        # Dev build on a dirty tree still builds and says so.
        (self.repo / "mod" / "thumbnail.png").write_bytes(b"PNGFAKE2")
        self.assertEqual(self._build(), 0, self.build_log)
        man = self._manifest()
        self.assertEqual((man["git_commit"], man["git_dirty"], man["git_dirty_count"]), (head, True, 1))
        self.assertIn("有 `1` 处未提交改动", (self.repo / "receipt.md").read_text(encoding="utf-8"))

    def test_build_outside_git_still_works(self) -> None:
        self._seed_fixture()
        shutil.rmtree(self.repo / ".git", onexc=lambda f, p, _e: (os.chmod(p, 0o700), f(p)))
        self.assertEqual(self._build(), 0, self.build_log)
        man = self._manifest()
        self.assertIsNone(man["git_commit"])
        self.assertIsNone(man["git_dirty"])

    def test_release_flag_refuses_dirty_tree_without_building(self) -> None:
        self._seed_fixture()
        (self.repo / "mod" / "extra.txt").write_text("x\n", encoding="utf-8")
        fake_build = mock.Mock(return_value=0)
        err = io.StringIO()
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build), contextlib.redirect_stderr(err):
            rc = self.bsr.main(["--release"])
        self.assertEqual(rc, 2)
        fake_build.assert_not_called()
        self.assertIn("REFUSED", err.getvalue())
        self.assertIn("mod/extra.txt", err.getvalue())

    def test_release_flag_builds_clean_tree_and_dev_default_is_unchanged(self) -> None:
        self._seed_fixture()
        head = _git(self.repo, "rev-parse", "HEAD")
        fake_build = mock.Mock(return_value=0)
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.bsr.main(["--release", "--preserve-base"]), 0)
        fake_build.assert_called_once()
        kw = fake_build.call_args.kwargs
        self.assertTrue(kw["preserve_base"])
        self.assertEqual((kw["git_info"]["commit"], kw["git_info"]["dirty"]), (head, False))

        # The gate script's dev build (--preserve-base, no --release) never consults git up front.
        (self.repo / "mod" / "extra.txt").write_text("x\n", encoding="utf-8")
        fake_build.reset_mock()
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build), mock.patch.object(self.bsr, "release_preflight") as pre:
            self.assertEqual(self.bsr.main(["--preserve-base"]), 0)
        pre.assert_not_called()
        kw = fake_build.call_args.kwargs
        self.assertEqual(
            (kw["preserve_base"], kw["version"], kw["git_info"], kw["out_mod"], kw["out_dotmod"], kw["source_base"]),
            (True, VERSION, None, self.bsr.OUT_MOD, self.bsr.OUT_DOTMOD, None),
        )

    def test_release_refuses_a_version_other_than_the_central_one(self) -> None:
        self._seed_fixture()
        fake_build = mock.Mock(return_value=0)
        err = io.StringIO()
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build), mock.patch.object(
            self.bsr, "release_preflight", wraps=self.bsr.release_preflight
        ) as pre, contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = self.bsr.main(["--release", "--preserve-base", "--version", "99.0.0"])
        self.assertEqual(rc, 2)
        fake_build.assert_not_called()
        pre.assert_not_called()
        self.assertIn("REFUSED: version check failed", err.getvalue())
        self.assertIn(f"--version '99.0.0' is not the central version '{VERSION}'", err.getvalue())
        # The dev build still takes any --version (the companion and test fixtures rely on it).
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build):
            self.assertEqual(self.bsr.main(["--preserve-base", "--version", "99.0.0"]), 0)
        self.assertEqual(fake_build.call_args.kwargs["version"], "99.0.0")

    def test_release_refuses_disagreeing_version_sites(self) -> None:
        self._seed_fixture()
        desc = self.repo / "mod" / "descriptor.mod"
        desc.write_bytes(desc.read_bytes().replace(f'version="{VERSION}"'.encode(), b'version="0.0.9"', 1))
        _git(self.repo, "commit", "-q", "-am", "stale descriptor")
        self.assertEqual(self.bsr.git_state(self.repo)["dirty"], False)
        fake_build = mock.Mock(return_value=0)
        err = io.StringIO()
        with mock.patch.object(self.bsr, "ROOT", self.repo), mock.patch.object(self.bsr, "build_standalone", fake_build), contextlib.redirect_stderr(err):
            rc = self.bsr.main(["--release"])
        self.assertEqual(rc, 2)
        fake_build.assert_not_called()
        self.assertIn("mod/descriptor.mod: expected exactly one", err.getvalue())
        self.assertIn("'0.0.9'", err.getvalue())

        # A repo without the version sites at all is refused the same way.
        self.assertTrue(self.bsr.release_version_problems(VERSION, self.repo))
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(len(self.bsr.release_version_problems(VERSION, Path(td))), len(VERSION_SITES))
        self.assertEqual(self.bsr.release_version_problems(VERSION, ROOT), dhge_version.version_site_mismatches(ROOT))

    def test_verify_only_warns_about_a_dirty_build(self) -> None:
        out_mod = self.repo / "release_standalone" / "ShatteredDawn"
        out_mod.mkdir(parents=True)
        manifest = out_mod.parent / ".dhge_build_manifest.json"

        def run() -> tuple[int, str]:
            out = io.StringIO()
            with mock.patch.object(self.bsr, "verify_standalone", return_value=0) as ver, contextlib.redirect_stdout(out):
                rc = self.bsr.main(["--verify-only", "--out-mod", str(out_mod)])
            ver.assert_called_once()
            return rc, out.getvalue()

        rc, log = run()
        self.assertEqual((rc, log), (0, ""))
        manifest.write_text(json.dumps({"git_commit": "abc123", "git_dirty": False, "git_dirty_count": 0}), encoding="utf-8")
        self.assertEqual(run(), (0, ""))
        manifest.write_text(json.dumps({"git_commit": "abc123", "git_dirty": None, "git_dirty_count": 0}), encoding="utf-8")
        self.assertEqual(run(), (0, ""))
        manifest.write_text(json.dumps({"git_commit": "abc123", "git_dirty": True, "git_dirty_count": 7}), encoding="utf-8")
        rc, log = run()
        self.assertEqual(rc, 0)
        self.assertEqual(
            log.strip().splitlines()[-1],
            "[STANDALONE VERIFY] WARN: this package was built from a dirty tree (git_dirty=true, 7 uncommitted "
            "entries under mod/ tools/ at abc123); it is a dev build, not a release build",
        )
        manifest.write_text("{not json", encoding="utf-8")
        rc, log = run()
        self.assertIn("WARN: cannot read .dhge_build_manifest.json", log)

    def test_release_and_verify_only_conflict(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            self.bsr.main(["--release", "--verify-only"])
        self.assertEqual(cm.exception.code, 2)


class TestGenCheckOverlay(unittest.TestCase):
    def setUp(self) -> None:
        import dhge_v630_gencheck as gc

        self.gc = gc
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _quiet(self, fn, *a, **kw):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = fn(*a, **kw)
        return rc, out.getvalue() + err.getvalue()

    def test_text_encoding_emulation_matches_real_writes(self) -> None:
        text = "l_english:\n DHGE_k:0 \"Ä 值\"\n\tx = { a }\n"
        combos = [(enc, nl) for enc in ("utf-8", "utf-8-sig", None) for nl in (None, "", "\n", "\r\n")]
        for i, (enc, nl) in enumerate(combos):
            real = self.root / f"real_{i}.txt"
            real.write_text(text, encoding=enc, newline=nl)
            overlay = self.gc.Overlay()
            virt = self.root / f"virt_{i}.txt"
            with self.gc.capture_writes(overlay):
                virt.write_text(text, encoding=enc, newline=nl)
                with open(self.root / f"open_{i}.txt", "w", encoding=enc, newline=nl) as fh:
                    fh.write(text)
                self.assertEqual(virt.read_text(encoding=enc), real.read_text(encoding=enc))
            self.assertFalse(virt.exists())
            self.assertEqual(overlay.files[self.gc._key(virt)], real.read_bytes(), (enc, nl))
            self.assertEqual(overlay.files[self.gc._key(self.root / f"open_{i}.txt")], real.read_bytes(), (enc, nl))

    def test_overlay_never_touches_disk_and_sees_its_own_writes(self) -> None:
        existing = self.root / "a.txt"
        existing.write_bytes(b"old\n")
        doomed = self.root / "b.txt"
        doomed.write_bytes(b"bye\n")
        snap = _tree_hashes(self.root)
        orig_remove, orig_write_text, orig_open = os.remove, Path.write_text, open
        overlay = self.gc.Overlay()
        with self.gc.capture_writes(overlay):
            existing.write_text(existing.read_text(encoding="utf-8") + "new\n", encoding="utf-8", newline="\n")
            self.assertEqual(existing.read_text(encoding="utf-8"), "old\nnew\n")
            with existing.open("ab") as fh:
                fh.write(b"tail\n")
            self.assertEqual(existing.read_bytes(), b"old\nnew\ntail\n")
            self.assertEqual(existing.stat().st_size, len(b"old\nnew\ntail\n"))
            fresh_dir = self.root / "sub" / "deeper"
            fresh_dir.mkdir(parents=True, exist_ok=True)
            self.assertTrue(fresh_dir.is_dir())
            (fresh_dir / "c.bin").write_bytes(b"\x00\x01")
            self.assertTrue((fresh_dir / "c.bin").is_file())
            doomed.unlink()
            self.assertFalse(doomed.exists())
            with self.assertRaises(FileNotFoundError):
                doomed.read_text(encoding="utf-8")
            os.makedirs(self.root / "made", exist_ok=True)
            with self.assertRaises(self.gc.CheckRefused):
                os.remove(existing)
            with self.assertRaises(self.gc.CheckRefused):
                shutil.copyfile(existing, self.root / "copy.txt")
            with self.assertRaises(self.gc.CheckRefused):
                subprocess.run(["git", "--version"])
        self.assertEqual(_tree_hashes(self.root), snap)
        self.assertFalse((self.root / "sub").exists())
        self.assertFalse((self.root / "made").exists())
        # Patches are gone again.
        probe = self.root / "probe.txt"
        probe.write_text("x", encoding="utf-8")
        self.assertTrue(probe.is_file())
        self.assertIs(os.remove, orig_remove)
        self.assertIs(Path.write_text, orig_write_text)
        self.assertIs(open, orig_open)
        os.remove(probe)

    def test_os_path_and_mkdir_follow_the_overlay(self) -> None:
        on_disk = self.root / "disk.txt"
        on_disk.write_bytes(b"x")
        (self.root / "disk_dir").mkdir()
        snap = _tree_hashes(self.root)
        orig = (os.path.exists, os.path.isfile, os.path.isdir, os.mkdir, os.makedirs)
        overlay = self.gc.Overlay()
        with self.gc.capture_writes(overlay):
            new = self.root / "new" / "file.txt"
            self.assertFalse(os.path.exists(new))
            new.parent.mkdir()
            new.write_text("v", encoding="utf-8")
            for p in (new, str(new)):
                self.assertTrue(os.path.exists(p))
                self.assertTrue(os.path.isfile(p))
                self.assertFalse(os.path.isdir(p))
            self.assertTrue(os.path.isdir(new.parent))
            self.assertFalse(os.path.isfile(new.parent))
            self.assertTrue(os.path.isfile(on_disk))
            on_disk.unlink()
            self.assertFalse(os.path.exists(on_disk))
            self.assertFalse(os.path.isfile(on_disk))
            self.assertFalse(on_disk.exists())

            # Path.mkdir: FileExistsError unless exist_ok on a directory; FileNotFoundError without parents.
            with self.assertRaises(FileExistsError):
                (self.root / "disk_dir").mkdir()
            (self.root / "disk_dir").mkdir(exist_ok=True)
            with self.assertRaises(FileExistsError):
                new.parent.mkdir()
            new.parent.mkdir(exist_ok=True)
            with self.assertRaises(FileExistsError):
                new.mkdir(exist_ok=True)
            (self.root / "disk.txt").write_text("back", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                (self.root / "disk.txt").mkdir(exist_ok=True)
            with self.assertRaises(FileNotFoundError):
                (self.root / "no" / "parent").mkdir()
            (self.root / "a" / "b" / "c").mkdir(parents=True)
            self.assertTrue((self.root / "a" / "b").is_dir())
            self.assertTrue(os.path.isdir(self.root / "a"))
            with self.assertRaises(FileExistsError):
                (self.root / "a" / "b" / "c").mkdir(parents=True)
            # os.mkdir / os.makedirs behave the same.
            with self.assertRaises(FileExistsError):
                os.mkdir(self.root / "a")
            with self.assertRaises(FileNotFoundError):
                os.mkdir(self.root / "x" / "y")
            os.mkdir(self.root / "x")
            with self.assertRaises(FileExistsError):
                os.makedirs(self.root / "a" / "b")
            os.makedirs(self.root / "a" / "b", exist_ok=True)
            os.makedirs(self.root / "m" / "n")
            self.assertTrue((self.root / "m").is_dir())
        self.assertEqual(_tree_hashes(self.root), snap)
        for name in ("new", "a", "x", "m"):
            self.assertFalse((self.root / name).exists(), name)
        self.assertEqual((os.path.exists, os.path.isfile, os.path.isdir, os.mkdir, os.makedirs), orig)

    def test_low_level_and_copy_calls_are_refused(self) -> None:
        src = self.root / "src.txt"
        src.write_bytes(b"data")
        snap = _tree_hashes(self.root)
        import _io

        src_stat = os.stat(src)
        saved = {n: Path.__dict__.get(n) for n in ("copy", "copy_into", "symlink_to", "hardlink_to", "rmdir", "chmod", "lchmod")}
        orig_os = (os.open, os.fdopen, os.symlink, os.link, os.truncate, os.chmod, os.utime)
        orig_io = (io.open, io.FileIO, _io.open, _io.FileIO)
        # Each entry: the name the refusal must quote, and the call.
        calls = {
            "os.open": ("os.open", lambda: os.open(self.root / "o.txt", os.O_WRONLY | os.O_CREAT)),
            "os.fdopen": ("os.fdopen", lambda: os.fdopen(0, "rb")),
            "os.symlink": ("os.symlink", lambda: os.symlink(src, self.root / "s.txt")),
            "os.link": ("os.link", lambda: os.link(src, self.root / "h.txt")),
            "os.truncate": ("os.truncate", lambda: os.truncate(src, 0)),
            "os.chmod": ("os.chmod", lambda: os.chmod(src, 0o444)),
            "os.utime": ("os.utime", lambda: os.utime(src, (0, 0))),
            "Path.symlink_to": ("Path.symlink_to", lambda: (self.root / "s.txt").symlink_to(src)),
            "Path.hardlink_to": ("Path.hardlink_to", lambda: (self.root / "h.txt").hardlink_to(src)),
            "Path.rmdir": ("Path.rmdir", lambda: self.root.rmdir()),
            "Path.chmod": ("Path.chmod", lambda: src.chmod(0o444)),
            "io.FileIO w": ("io.FileIO", lambda: io.FileIO(self.root / "f.txt", "w")),
            "io.FileIO a": ("io.FileIO", lambda: io.FileIO(src, "a")),
            "io.FileIO r+": ("io.FileIO", lambda: io.FileIO(src, "r+")),
            "_io.FileIO wb": ("io.FileIO", lambda: _io.FileIO(str(self.root / "f.txt"), "wb")),
            "_io.open w": ("_io.open", lambda: _io.open(self.root / "r.txt", "w", encoding="utf-8")),
            "_io.open xb": ("_io.open", lambda: _io.open(str(self.root / "r.bin"), "xb")),
            "_io.open a": ("_io.open", lambda: _io.open(src, "a", encoding="utf-8")),
        }
        if hasattr(Path, "lchmod"):
            calls["Path.lchmod"] = ("Path.lchmod", lambda: src.lchmod(0o444))
        if hasattr(Path, "copy"):
            calls["Path.copy"] = ("Path.copy", lambda: src.copy(self.root / "c.txt"))
            calls["Path.copy_into"] = ("Path.copy_into", lambda: src.copy_into(self.root / "sub"))
        overlay = self.gc.Overlay()
        with self.gc.capture_writes(overlay):
            for key, (name, call) in calls.items():
                with self.subTest(call=key), self.assertRaises(self.gc.CheckRefused) as cm:
                    call()
                self.assertIn(f"cannot contain {name}()", str(cm.exception))
            # Reads still work: FileIO and _io.open on a disk file, _io.open on a file this run wrote,
            # and both on an int descriptor (importlib writes .pyc files that way).
            with io.FileIO(src, "r") as fh:
                self.assertEqual(fh.read(), b"data")
            with _io.open(src, "rb") as fh:
                self.assertEqual(fh.read(), b"data")
            fresh = self.root / "fresh.txt"
            fresh.write_bytes(b"new")
            with _io.open(fresh, "rb") as fh:
                self.assertEqual(fh.read(), b"new")
            with self.subTest(call="io.FileIO on an overlay path"), self.assertRaises(self.gc.CheckRefused) as cm:
                io.FileIO(fresh, "r")
            self.assertIn("cannot contain io.FileIO() on a path this run wrote", str(cm.exception))
            r_fd, w_fd = os.pipe()
            with _io.open(w_fd, "wb") as w, io.FileIO(r_fd, "r") as r:
                w.write(b"fd")
                w.flush()
                self.assertEqual(r.read(2), b"fd")
        self.assertEqual(set(overlay.files), {self.gc._key(self.root / "fresh.txt")})
        self.assertEqual(_tree_hashes(self.root), snap)
        self.assertEqual((os.stat(src).st_mode, os.stat(src).st_mtime_ns), (src_stat.st_mode, src_stat.st_mtime_ns))
        self.assertEqual({n: Path.__dict__.get(n) for n in saved}, saved)
        self.assertEqual((os.open, os.fdopen, os.symlink, os.link, os.truncate, os.chmod, os.utime), orig_os)
        self.assertEqual((io.open, io.FileIO, _io.open, _io.FileIO), orig_io)
        self.assertIs(io.FileIO, _io.FileIO)

        calls = {k: v[1] for k, v in calls.items()}
        calls["io.FileIO"] = calls["io.FileIO w"]
        for name, call in (("os.open", calls["os.open"]), ("Path.copy", calls.get("Path.copy")), ("Path.symlink_to", calls["Path.symlink_to"]),
                           ("io.FileIO", calls["io.FileIO"]), ("os.utime", calls["os.utime"])):
            if call is None:
                continue
            with self.subTest(run_check=name):
                rc, log = self._quiet(self.gc.run_check, "t", call, self.root)
                self.assertEqual(rc, 2, log)
                self.assertIn(f"cannot contain {name}()", log)
        self.assertEqual(_tree_hashes(self.root), snap)

    def test_process_launchers_are_refused(self) -> None:
        # A child process writes outside the overlay. The arguments would fail harmlessly even if a refusal broke:
        # the shell commands do nothing and every program path does not exist.
        bogus = str(self.root / "no_such_program")
        names = [n for n in ("system", "popen", "startfile", "posix_spawn", "posix_spawnp",
                             "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
                             "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe")
                 if hasattr(os, n)]
        self.assertTrue({"system", "popen", "execv", "spawnv"} <= set(names), names)

        def args(n: str) -> tuple:
            if n in ("system", "popen"):
                return ("exit 0",)
            if n == "startfile":
                return (bogus,)
            if n.startswith("posix_spawn"):
                return (bogus, [bogus], {})
            tail = (bogus,) if n[-1] == "l" or n[-2:] in ("le", "lp") or n.endswith("lpe") else ([bogus],)
            if n.startswith("spawn"):
                return (os.P_WAIT, bogus) + tail + (({},) if n.endswith("e") else ())
            return (bogus,) + tail + (({},) if n.endswith("e") else ())

        orig = {n: getattr(os, n) for n in names}
        overlay = self.gc.Overlay()
        with self.gc.capture_writes(overlay):
            for n in names:
                with self.subTest(call=n), self.assertRaises(self.gc.CheckRefused) as cm:
                    getattr(os, n)(*args(n))
                self.assertIn(f"cannot contain os.{n}()", str(cm.exception))
        self.assertEqual({n: getattr(os, n) for n in names}, orig)
        self.assertEqual(len(overlay.refusals), len(names))
        rc, log = self._quiet(self.gc.run_check, "t", lambda: os.system("exit 0"), self.root)
        self.assertEqual(rc, 2, log)
        self.assertIn("cannot contain os.system()", log)

    def test_a_generator_cannot_swallow_a_refusal(self) -> None:
        self.assertTrue(issubclass(self.gc.CheckRefused, BaseException))
        self.assertFalse(issubclass(self.gc.CheckRefused, Exception))
        target = self.root / "out.txt"
        target.write_bytes(b"same\n")
        snap = _tree_hashes(self.root)

        def catches_exception() -> None:
            try:
                os.replace(target, self.root / "elsewhere.txt")
            except Exception:
                pass
            target.write_bytes(b"same\n")

        def catches_everything() -> None:
            try:
                os.replace(target, self.root / "elsewhere.txt")
            except BaseException:
                pass
            target.write_bytes(b"same\n")

        rc, log = self._quiet(self.gc.run_check, "t", catches_exception, self.root)
        self.assertEqual(rc, 2, log)
        self.assertIn("FAIL: --check cannot contain os.replace()", log)
        rc, log = self._quiet(self.gc.run_check, "t", catches_everything, self.root)
        self.assertEqual(rc, 2, log)
        self.assertIn("FAIL: the generator caught a refused call: --check cannot contain os.replace()", log)
        self.assertNotIn("identical", log)
        self.assertEqual(_tree_hashes(self.root), snap)

    def test_run_check_exit_codes(self) -> None:
        target = self.root / "out.txt"
        target.write_bytes(b"line1\nline2\n")

        def same() -> None:
            target.write_text("line1\nline2\n", encoding="utf-8", newline="\n")

        def different() -> None:
            target.write_text("line1\nLINE2\n", encoding="utf-8", newline="\n")
            (self.root / "brand_new.txt").write_text("x\n", encoding="utf-8")

        def crlf_only() -> None:
            target.write_text("line1\nline2\n", encoding="utf-8", newline="\r\n")

        def refused() -> None:
            os.replace(target, self.root / "elsewhere.txt")

        def exits_nonzero() -> None:
            target.write_text("line1\nline2\n", encoding="utf-8", newline="\n")
            sys.exit(1)

        snap = _tree_hashes(self.root)
        rc, log = self._quiet(self.gc.run_check, "t", same, self.root)
        self.assertEqual(rc, 0, log)
        self.assertIn("1 outputs: 1 identical, 0 not reproduced", log)
        rc, log = self._quiet(self.gc.run_check, "t", different, self.root)
        self.assertEqual(rc, 1, log)
        self.assertIn("differs: out.txt", log)
        self.assertIn("first difference at line 2", log)
        self.assertIn("+LINE2", log)
        self.assertIn("missing on disk: brand_new.txt", log)
        rc, log = self._quiet(self.gc.run_check, "t", crlf_only, self.root)
        self.assertEqual(rc, 1, log)
        self.assertIn("only line endings differ", log)
        rc, log = self._quiet(self.gc.run_check, "t", refused, self.root)
        self.assertEqual(rc, 2, log)
        self.assertIn("cannot contain os.replace", log)
        rc, log = self._quiet(self.gc.run_check, "t", exits_nonzero, self.root)
        self.assertEqual(rc, 2, log)
        rc, log = self._quiet(self.gc.run_check, "t", same, self.root, required=((self.root / "nope", "needs nope"),))
        self.assertEqual(rc, 2, log)
        self.assertIn("required input missing", log)
        self.assertEqual(_tree_hashes(self.root), snap)


class TestBookmark1950FixedPoint(unittest.TestCase):
    STATE = (
        "state = {\n\tid = 940\n\thistory = {\n\t\towner = SYR\n\t\tadd_core_of = SYR\t\n"
        "\t}\n\tprovinces = {\n\t\t11951 \n\t}\n}\n"
    )

    def setUp(self) -> None:
        import build_1950_bookmark as bb

        self.bb = bb

    def test_block_insert_is_a_fixed_point(self) -> None:
        bb = self.bb
        body = ["owner = SYR", "add_core_of = SYR"]
        once = bb.with_1950_block(self.STATE, body)
        self.assertEqual(bb.with_1950_block(once, body), once)
        self.assertEqual(bb.with_1950_block(bb.with_1950_block(once, body), body), once)
        # Exactly one blank line before the block; the trailing tab of the last content line is kept.
        self.assertIn(f"\t\tadd_core_of = SYR\t\n\n\t\t{bb.MARK50_START}\n\t\t1950.1.1 = {{\n", once)
        self.assertEqual(once.count(bb.MARK50_START), 1)
        # Any run of blank lines left by older runs collapses to the same text.
        for extra in ("\n", "\n\n\n\n", "\n\t\n  \n"):
            older = once.replace(f"\n\t\t{bb.MARK50_START}", f"{extra}\n\t\t{bb.MARK50_START}")
            self.assertNotEqual(older, once)
            self.assertEqual(bb.with_1950_block(older, body), once, repr(extra))
        # A changed body replaces the block in place.
        other = bb.with_1950_block(once, ["owner = ISR"])
        self.assertIn("\t\t\towner = ISR\n", other)
        self.assertNotIn("owner = SYR\n\t\t\tadd_core_of", other)
        self.assertEqual(bb.with_1950_block(other, body), once)

    def test_base_hash_ignores_the_generators_own_output(self) -> None:
        bb = self.bb
        h = bb.pre1950_sha256(self.STATE)
        once = bb.with_1950_block(self.STATE, ["owner = SYR"])
        self.assertEqual(bb.pre1950_sha256(once), h)
        self.assertEqual(bb.pre1950_sha256(bb.with_1950_block(once, ["owner = ISR"])), h)
        self.assertEqual(bb.pre1950_sha256(once.replace("\n\n\t\t#", "\n\n\n\n\t\t#")), h)
        # A real edit to the text the block is added to changes it.
        self.assertNotEqual(bb.pre1950_sha256(self.STATE.replace("id = 940", "id = 941")), h)

    def test_manifest_hashes_match_the_state_files(self) -> None:
        bb = self.bb
        man = json.loads(bb.MANIFEST_1950_PATH.read_text(encoding="utf-8"))
        self.assertEqual(man["count"], len(man["states"]))
        self.assertGreater(len(man["states"]), 800)
        bad = []
        for rel, meta in man["states"].items():
            raw = (bb.MOD_DIR / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), rel)
            text = raw.decode("utf-8").replace("\r\n", "\n")
            if meta["base_sha256"] != bb.pre1950_sha256(text):
                bad.append(rel)
            # One blank line, never more, between the history content and the 1950 block.
            self.assertRegex(text, r"[^\n]\n\n\t\t" + re.escape(bb.MARK50_START), rel)
        self.assertEqual(bad, [])

    @skip_unless_worktree_eol()
    def test_state_files_keep_lf(self) -> None:
        man = json.loads(self.bb.MANIFEST_1950_PATH.read_text(encoding="utf-8"))
        crlf = [rel for rel in man["states"] if b"\r\n" in (self.bb.MOD_DIR / rel).read_bytes()]
        self.assertEqual(crlf, [])


class TestGeneratorCheckFlag(unittest.TestCase):
    def test_every_generator_has_a_check_flag(self) -> None:
        import importlib

        for name in GENERATORS:
            mod = importlib.import_module(name)
            self.assertTrue(callable(getattr(mod, "_cli", None)), name)
            src = (TOOLS / f"{name}.py").read_text(encoding="utf-8")
            self.assertIn('"--check"', src, name)
            self.assertIn(f'run_check(\n            "{name}"' if name == "generate_global_puppets" else f'run_check("{name}", main,', src, name)
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit):
                mod._cli(["--help"])
            self.assertIn("--check", out.getvalue())

    def test_cli_without_check_runs_main_and_with_check_does_not(self) -> None:
        import importlib

        import dhge_v630_gencheck

        for name in GENERATORS:
            mod = importlib.import_module(name)
            with self.subTest(generator=name):
                with mock.patch.object(mod, "main", return_value=0) as main, mock.patch.object(
                    dhge_v630_gencheck, "run_check", side_effect=AssertionError("plain run must not go through run_check")
                ):
                    self.assertEqual(mod._cli([]), 0)
                main.assert_called_once_with()
                with mock.patch.object(mod, "main", side_effect=AssertionError("--check must not call main itself")) as main, mock.patch.object(
                    dhge_v630_gencheck, "run_check", return_value=0
                ) as rc:
                    self.assertEqual(mod._cli(["--check"]), 0)
                main.assert_not_called()
                rc.assert_called_once()
                self.assertEqual(rc.call_args.args[0], name)
                self.assertIs(rc.call_args.args[1], main)

    def test_1950_check_fails_clearly_without_the_standalone_states(self) -> None:
        import build_1950_bookmark as bb

        with tempfile.TemporaryDirectory() as td:
            err = io.StringIO()
            missing = Path(td) / "ShatteredDawn" / "history" / "states"
            with mock.patch.object(bb, "BASE_STATES_DIR", missing), mock.patch.object(bb, "main", side_effect=AssertionError("must not run")), contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = bb._cli(["--check"])
        self.assertEqual(rc, 2)
        self.assertIn("[build_1950_bookmark --check] FAIL: required input missing", err.getvalue())
        self.assertIn(str(missing), err.getvalue())
        self.assertIn("build release_standalone/ShatteredDawn first", err.getvalue())
        self.assertNotIn("generator raised", err.getvalue())

    def test_puppet_check_fails_clearly_without_the_standalone_map(self) -> None:
        import generate_global_puppets as gen

        with tempfile.TemporaryDirectory() as td:
            err = io.StringIO()
            with mock.patch.object(gen, "SA", Path(td) / "ShatteredDawn"), mock.patch.object(gen, "main", side_effect=AssertionError("must not run")), contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = gen._cli(["--check"])
        self.assertEqual(rc, 2)
        self.assertIn("required input missing", err.getvalue())
        self.assertIn("definition.csv", err.getvalue())
        self.assertIn("build release_standalone/ShatteredDawn first", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
