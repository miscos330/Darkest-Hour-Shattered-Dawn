"""v6.3.0: the harness handles the perf accelerator the user installed in the game folder.

Functional live tests may run with it on; perf baselines and crash repro run with -PerfAccelOff,
which renames version.dll for the session and renames it back on restore after a hash check.
Sandbox runs (-SandboxRoot) use a fake game folder, so the real game folder is never touched.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SESSION_PS1 = ROOT / "tests" / "harness" / "hoi4_session.ps1"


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


# hoi4_session.ps1 sandbox runs need Windows: tasklist, Get-Process hoi4, backslash paths and Start-Process
# of a dummy .exe. GitHub's ubuntu runners ship pwsh, so a PowerShell on PATH is not enough.
WINDOWS_ONLY = unittest.skipUnless(os.name == "nt", "hoi4_session.ps1 sandbox runs are Windows-only")


@WINDOWS_ONLY
class PerfAccelSwitch(unittest.TestCase):
    def setUp(self) -> None:
        self.hosts = _ps_hosts()
        if not self.hosts:
            self.skipTest("no PowerShell on PATH")
        if _hoi4_running():
            self.skipTest("hoi4 is running; the session script refuses to start or restore")
        self.tmp = Path(tempfile.mkdtemp(prefix="dhge_accel_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _root(self, name: str, installed: bool) -> Path:
        root = self.tmp / name
        user = root / "user"
        (user / "mod").mkdir(parents=True)
        (user / "save games").mkdir()
        (user / "logs").mkdir()
        (user / "dlc_load.json").write_text('{"enabled_mods":["mod/x.mod"],"disabled_dlcs":[]}', encoding="utf-8")
        for n in ("continue_game.json", "settings.txt", "pdx_settings.txt", "gameplaysettings.txt"):
            (user / n).write_text(f"{n} original\n", encoding="utf-8")
        (user / "mod" / "dhge_standalone.mod").write_text('name="x"\n', encoding="utf-8")
        if installed:
            # in sandbox mode the game folder is the sandbox root
            (root / "version.dll").write_bytes(b"proxy-loader-bytes")
            (root / "plugins").mkdir()
            (root / "plugins" / "hoi4_perf_accel.dll").write_bytes(b"plugin-bytes")
        return root

    def _run(self, exe: str, root: Path, mode: str, session: str, *extra: str) -> subprocess.CompletedProcess:
        cmd = [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SESSION_PS1),
               "-Mode", mode, "-Session", session, "-SandboxRoot", str(root)]
        if mode == "start":
            cmd += ["-Profile", "standalone_v105", "-MinFreeGB", "0"]
        return subprocess.run(cmd + list(extra), capture_output=True, text=True, encoding="utf-8", errors="replace")

    def test_off_renames_and_restore_puts_it_back(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"off_{name}", installed=True)
                r = self._run(exe, root, "start", "s1", "-PerfAccelOff")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertFalse((root / "version.dll").exists())
                self.assertTrue((root / "version.dll.dhge_session_off").exists())
                out = root / "runs" / "s1"
                self.assertEqual(json.loads((out / "session.json").read_text(encoding="utf-8"))["perf_accel"],
                                 "off_for_session")
                r = self._run(exe, root, "restore", "s1")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual((root / "version.dll").read_bytes(), b"proxy-loader-bytes")
                self.assertFalse((root / "version.dll.dhge_session_off").exists())
                report = (out / "restore_report.txt").read_text(encoding="utf-8")
                self.assertIn("switched back on", report)
                self.assertIn("not loaded during this session", report)

    def test_on_by_default_is_recorded_and_untouched(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"on_{name}", installed=True)
                r = self._run(exe, root, "start", "s2")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("perf    ON", r.stdout)
                self.assertTrue((root / "version.dll").exists())
                out = root / "runs" / "s2"
                self.assertEqual(json.loads((out / "session.json").read_text(encoding="utf-8"))["perf_accel"],
                                 "on_user_installed")
                # the plugin writes its log at launch; simulate that
                (root / "plugins" / "hoi4_perf_accel.log").write_text("[READY] test\n", encoding="utf-8")
                r = self._run(exe, root, "restore", "s2")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue((out / "perf_accel_session.log").exists())
                self.assertTrue((root / "plugins" / "hoi4_perf_accel.log").exists(), "the user's log is kept")
                self.assertIn("LOADED during this session",
                              (out / "restore_report.txt").read_text(encoding="utf-8"))

    def test_enable_staged_refused_when_user_has_one(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"en_{name}", installed=True)
                r = self._run(exe, root, "start", "s3", "-EnablePerfAccel")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("Drop -EnablePerfAccel", r.stdout + r.stderr)
                self.assertTrue((root / "version.dll").exists())
                self.assertFalse((root / "runs" / "ACTIVE_SESSION.txt").exists())

    def test_off_without_install_is_a_noop(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"none_{name}", installed=False)
                r = self._run(exe, root, "start", "s4", "-PerfAccelOff")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("not installed, nothing to do", r.stdout)
                r = self._run(exe, root, "restore", "s4")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertFalse((root / "version.dll").exists())

    def test_changed_dll_blocks_rename_back(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self._root(f"chg_{name}", installed=True)
                r = self._run(exe, root, "start", "s5", "-PerfAccelOff")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                (root / "version.dll.dhge_session_off").write_bytes(b"tampered")
                r = self._run(exe, root, "restore", "s5")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("changed during the session", r.stdout + r.stderr)
                self.assertFalse((root / "version.dll").exists(), "never renames a changed file back")


if __name__ == "__main__":
    unittest.main(verbosity=2)
