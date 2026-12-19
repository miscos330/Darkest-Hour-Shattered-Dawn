"""v6.3.0: the local launcher stub must not share its name with the Workshop item.

HOI4 keys mods by the descriptor's name=. With the local build stub and the Workshop descriptor both named
"Darkest Hour: Shattered Dawn", the launcher kept only one of them and the game started without the mod.
The build now names the stub LOCAL_STUB_NAME (the package's own descriptor.mod keeps MOD_NAME), verify
refuses a stub named MOD_NAME, and hoi4_session.ps1 refuses to start a profile whose descriptor shares its
name with another *.mod in the user's mod folder. Harness tests run in a sandbox (-SandboxRoot), never in the
real user folder.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import build_standalone_release as bsr  # noqa: E402
from bump_version import CREDITS_REL, default_credits_note  # noqa: E402

SESSION_PS1 = ROOT / "tests" / "harness" / "hoi4_session.ps1"
NO_GIT = {"commit": None, "dirty": None, "dirty_entries": [], "scope": ["mod", "tools"], "error": "test"}


def _ps_hosts() -> list[tuple[str, str]]:
    hosts = []
    for name in ("powershell", "pwsh"):
        exe = shutil.which(name)
        if exe:
            hosts.append((name, exe))
    return hosts


def _hoi4_running() -> bool:
    if not shutil.which("tasklist"):
        return False
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq hoi4.exe"], capture_output=True, text=True,
                       errors="replace")
    return "hoi4.exe" in r.stdout.lower()


class StubName(unittest.TestCase):
    def test_constants(self) -> None:
        self.assertEqual(bsr.MOD_NAME, "Darkest Hour: Shattered Dawn")
        self.assertEqual(bsr.LOCAL_STUB_NAME, "Darkest Hour: Shattered Dawn (local build)")
        self.assertNotEqual(bsr.LOCAL_STUB_NAME.casefold(), bsr.MOD_NAME.casefold())

    def test_render_keeps_package_name_by_default(self) -> None:
        rps = ["common/scripted_guis"]
        pkg = bsr.render_standalone_descriptor(rps, version="9.9.9")
        stub = bsr.render_standalone_descriptor(rps, version="9.9.9", local_path="D:/x", name=bsr.LOCAL_STUB_NAME)
        self.assertEqual(bsr.descriptor_name(pkg), bsr.MOD_NAME)
        self.assertEqual(bsr.descriptor_name(stub), bsr.LOCAL_STUB_NAME)
        self.assertNotIn("\npath=", pkg)
        self.assertIn('\npath="D:/x"\n', stub)

    def _fixture(self, root: Path) -> dict:
        mod_dir = root / "mod"
        out_mod = root / "release_standalone" / "ShatteredDawn"
        out_mod.mkdir(parents=True)
        rps = "\n".join(f'replace_path="path_{i}"' for i in range(95))
        (out_mod / "descriptor.mod").write_text(
            f'version="1.0.0"\nname="{bsr.MOD_NAME}"\n{rps}\nsupported_version="1.20.*"\npicture="thumbnail.png"\n',
            encoding="utf-8",
        )
        (mod_dir / "common" / "national_focus").mkdir(parents=True)
        (mod_dir / "common" / "national_focus" / "DHGE_gsu_focus.txt").write_text(
            "focus_tree = {\n\tid = DHGE_gsu\n\tfocus = { id = DHGE_gsu_1 }\n}\n", encoding="utf-8"
        )
        (mod_dir / "thumbnail.png").write_bytes(b"PNGFAKE")
        (mod_dir / "descriptor.mod").write_text('version="1.1.0"\n', encoding="utf-8")
        return {
            "version": "1.1.0",
            "mod_dir": mod_dir,
            "out_mod": out_mod,
            "out_dotmod": root / "release_standalone" / "dhge_standalone.mod",
            "dh_base": root / "absent_dh",
        }

    def test_build_writes_distinct_stub_and_verify_refuses_package_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            kw = self._fixture(Path(td))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = bsr.build_standalone(
                    preserve_base=True, dh_cn=Path(td) / "absent_cn", receipt_path=Path(td) / "receipt.md",
                    git_info=NO_GIT, **kw,
                )
            self.assertEqual(rc, 0, out.getvalue())
            pkg = (kw["out_mod"] / "descriptor.mod").read_text(encoding="utf-8")
            stub = kw["out_dotmod"].read_text(encoding="utf-8")
            self.assertEqual(bsr.descriptor_name(pkg), bsr.MOD_NAME)
            self.assertEqual(bsr.descriptor_name(stub), bsr.LOCAL_STUB_NAME)
            self.assertIn(f'path="{kw["out_mod"].as_posix()}"', stub)

            def verify() -> tuple[int, str]:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    code = bsr.verify_standalone(write_receipt=False, **kw)
                return code, buf.getvalue()

            self.assertEqual(verify()[0], 0)
            for bad in (bsr.MOD_NAME, bsr.MOD_NAME.upper() + " "):
                kw["out_dotmod"].write_text(stub.replace(bsr.LOCAL_STUB_NAME, bad), encoding="utf-8")
                code, log = verify()
                self.assertNotEqual(code, 0, bad)
                self.assertIn("the same as the Workshop item", log)
            kw["out_dotmod"].write_text(stub.replace(f'name="{bsr.LOCAL_STUB_NAME}"\n', ""), encoding="utf-8")
            code, log = verify()
            self.assertNotEqual(code, 0)
            self.assertIn("has no name=", log)


class ReleaseFillGate(unittest.TestCase):
    def test_release_refuses_a_fill_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self.assertEqual(bsr.fill_placeholder_problems(repo), [])
            credits = repo / CREDITS_REL
            credits.parent.mkdir(parents=True)
            credits.write_text("v9.9.9 pictures\n" + default_credits_note("9.9.9") + "\n", encoding="utf-8")
            problems = bsr.release_version_problems(bsr.VERSION, repo)
            fills = [p for p in problems if p.startswith("[fill-placeholder]")]
            self.assertEqual(len(fills), 1, problems)
            self.assertIn("HISTORICAL_PHOTO_CREDITS.txt:2", fills[0])
            credits.write_text("v9.9.9 pictures\nFILL is an ordinary word here.\n", encoding="utf-8")
            self.assertEqual(bsr.fill_placeholder_problems(repo), [])

    def test_live_repo_has_no_placeholder(self) -> None:
        self.assertEqual(bsr.fill_placeholder_problems(ROOT), [])


# hoi4_session.ps1 sandbox runs need Windows: tasklist, Get-Process hoi4, backslash paths and Start-Process
# of a dummy .exe. GitHub's ubuntu runners ship pwsh, so a PowerShell on PATH is not enough.
WINDOWS_ONLY = unittest.skipUnless(os.name == "nt", "hoi4_session.ps1 sandbox runs are Windows-only")


@WINDOWS_ONLY
class HarnessDuplicateNames(unittest.TestCase):
    PROFILE = "standalone_v105"  # enables mod/dhge_standalone.mod only

    def setUp(self) -> None:
        self.hosts = _ps_hosts()
        if not self.hosts:
            self.skipTest("no PowerShell on PATH")
        if _hoi4_running():
            self.skipTest("hoi4 is running; the session script refuses to start or restore")
        self.tmp = Path(tempfile.mkdtemp(prefix="dhge_stub_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _root(self, name: str, stub_name: str, workshop_name: str) -> Path:
        root = self.tmp / name
        user = root / "user"
        (user / "mod").mkdir(parents=True)
        (user / "save games").mkdir()
        (user / "logs").mkdir()
        (user / "dlc_load.json").write_text('{"enabled_mods":["mod/x.mod"],"disabled_dlcs":[]}', encoding="utf-8")
        for n in ("continue_game.json", "settings.txt", "pdx_settings.txt", "gameplaysettings.txt"):
            (user / n).write_text(f"{n} original\n", encoding="utf-8")
        (user / "mod" / "dhge_standalone.mod").write_text(
            f'version="6.3.0"\nname="{stub_name}"\npath="D:/x"\n', encoding="utf-8")
        # BOM + CRLF, as some launchers write them
        (user / "mod" / "ugc_3849924516.mod").write_bytes(
            b"\xef\xbb\xbf" + f'version="6.2.1"\r\nname="{workshop_name}"\r\nremote_file_id="3849924516"\r\n'.encode())
        return root

    def _run(self, exe: str, root: Path, mode: str, session: str, *extra: str) -> subprocess.CompletedProcess:
        cmd = [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SESSION_PS1),
               "-Mode", mode, "-Session", session, "-SandboxRoot", str(root)]
        if mode == "start":
            cmd += ["-Profile", self.PROFILE, "-MinFreeGB", "0"]
        return subprocess.run(cmd + list(extra), capture_output=True, text=True, encoding="utf-8", errors="replace")

    def test_duplicate_name_refuses_start_and_status_warns(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"dup_{name}", bsr.MOD_NAME, bsr.MOD_NAME)
                dlc_before = (root / "user" / "dlc_load.json").read_bytes()
                for extra in ((), ("-DryRun",)):
                    r = self._run(exe, root, "start", "d1", *extra)
                    msg = r.stdout + r.stderr
                    self.assertNotEqual(r.returncode, 0, msg)
                    self.assertIn("duplicate mod name", msg)
                    self.assertIn("mod/dhge_standalone.mod", msg)
                    self.assertIn("mod/ugc_3849924516.mod", msg)
                self.assertFalse((root / "runs" / "ACTIVE_SESSION.txt").exists())
                self.assertFalse((root / "runs" / "d1").exists())
                self.assertEqual((root / "user" / "dlc_load.json").read_bytes(), dlc_before)

                r = self._run(exe, root, "status", "d1")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("WARNING", r.stdout)
                self.assertIn(f"'{bsr.MOD_NAME}'", r.stdout)
                self.assertIn("mod/dhge_standalone.mod", r.stdout)
                self.assertIn("mod/ugc_3849924516.mod", r.stdout)

    def test_case_only_difference_is_a_duplicate(self) -> None:
        name, exe = self.hosts[0]
        root = self._root(f"case_{name}", bsr.MOD_NAME, bsr.MOD_NAME.upper())
        r = self._run(exe, root, "start", "c1", "-DryRun")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicate mod name", r.stdout + r.stderr)

    def test_distinct_names_start_and_restore(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"ok_{name}", bsr.LOCAL_STUB_NAME, bsr.MOD_NAME)
                # a moved-aside copy keeps its name but is not a *.mod, so HOI4 and the harness ignore it
                (root / "user" / "mod" / "dhge_standalone.mod.namediag_off").write_text(
                    f'name="{bsr.LOCAL_STUB_NAME}"\n', encoding="utf-8")
                r = self._run(exe, root, "status", "o1")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("mod names      : no duplicates (2 descriptors)", r.stdout)
                self.assertNotIn("WARNING", r.stdout)
                r = self._run(exe, root, "start", "o1")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                out = root / "runs" / "o1"
                self.assertEqual(json.loads((out / "session.json").read_text(encoding="utf-8"))["mods"],
                                 ["mod/dhge_standalone.mod"])
                r = self._run(exe, root, "restore", "o1")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertFalse((root / "runs" / "ACTIVE_SESSION.txt").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
