"""v6.3.0 close-out: hoi4_session.ps1 log freshness, companion dependency on the local stub, trimmed names.

    python -X utf8 -m unittest tools.test_v630_harness_close

1. restore gates logs_final/error.log only when error.log and game.log were written after session.json
   "started". Logs left from an earlier launch (the game died before opening its own) give
   "ERROR log check skipped: logs older than session start (...)" and hoi4_log.py is not run.
2. Companions declare dependencies={"Darkest Hour: Shattered Dawn"} (the Workshop item). When a profile
   enables mod/dhge_standalone.mod, named "... (local build)", the local companion descriptor the harness
   creates depends on the stub's real name instead. The companion package itself is not touched.
3. Mod names are trimmed and compared case-insensitively, like verify_standalone.

Everything runs with -SandboxRoot (fake user folder, dummy exe). The dependency tests also use a fake repo
that holds a copy of hoi4_session.ps1, so profiles.json and mod/descriptor.mod are test-owned. Nothing here
starts the game or touches the real user folder.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests" / "harness"
SESSION_PS1 = HARNESS / "hoi4_session.ps1"
FIXTURE = HARNESS / "fixtures" / "v630_v621_startup_error_log.txt"
PROFILES = HARNESS / "profiles.json"
WS_NAME = "Darkest Hour: Shattered Dawn"
STUB_NAME = WS_NAME + " (local build)"
GAME_LOG_OK = ("[23:10:17][no_game_date]: 4497 defines loaded\r\n"
               "[23:10:27][no_game_date]: Loaded 16939 provinces.\r\n"
               "[23:10:31][no_game_date]: Resetting game\r\n"
               "[23:10:33][1933.01.01.12]: Executing History from -1.1.1.1 to  2.1.1.1\r\n")
STALE = "ERROR log check skipped: logs older than session start"
COMPANION = ('version="6.2.0"\ntags={\n\t"Graphics"\n}\n'
             'name="Darkest Hour: Shattered Dawn \u2014 Colored Railways & FPS Map"\n'
             'dependencies={\n\t"%s"\n\t"Other Mod"\n}\nsupported_version="1.20.*"\npicture="thumbnail.png"\n')


def _ps_hosts() -> list[tuple[str, str]]:
    return [(n, e) for n in ("powershell", "pwsh") if (e := shutil.which(n))]


def _hoi4_running() -> bool:
    if not shutil.which("tasklist"):
        return False
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq hoi4.exe"], capture_output=True, text=True,
                       errors="replace")
    return "hoi4.exe" in r.stdout.lower()


def _user(root: Path, stub_text: str | None) -> Path:
    user = root / "user"
    (user / "mod").mkdir(parents=True)
    (user / "save games").mkdir()
    (user / "logs").mkdir()
    (user / "dlc_load.json").write_text('{"enabled_mods":["mod/x.mod"],"disabled_dlcs":[]}', encoding="utf-8")
    for n in ("continue_game.json", "settings.txt", "pdx_settings.txt", "gameplaysettings.txt"):
        (user / n).write_text(f"{n} original\n", encoding="utf-8")
    if stub_text is not None:
        (user / "mod" / "dhge_standalone.mod").write_text(stub_text, encoding="utf-8")
    (user / "save games" / "a.hoi4").write_bytes(b"save")
    return user


class SandboxBase(unittest.TestCase):
    def setUp(self) -> None:
        if os.name != "nt":
            self.skipTest("hoi4_session.ps1 sandbox runs are Windows-only")
        self.hosts = _ps_hosts()
        if not self.hosts:
            self.skipTest("no PowerShell on PATH")
        if _hoi4_running():
            self.skipTest("hoi4 is running; the session script refuses to start or restore")
        self.tmp = Path(tempfile.mkdtemp(prefix="dhge_hclose_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_ps(self, exe: str, script: Path, root: Path, mode: str, session: str, *extra: str,
               profile: str = "standalone_v105") -> subprocess.CompletedProcess:
        cmd = [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script),
               "-Mode", mode, "-Session", session, "-SandboxRoot", str(root)]
        if mode == "start":
            cmd += ["-Profile", profile, "-MinFreeGB", "0"]
        return subprocess.run(cmd + list(extra), capture_output=True, text=True, encoding="utf-8", errors="replace")

    def ok(self, r: subprocess.CompletedProcess) -> str:
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout


class StaticChecks(unittest.TestCase):
    def test_script_ascii_lf_and_hooks(self) -> None:
        raw = SESSION_PS1.read_bytes()
        self.assertTrue(raw.isascii())
        # git may check this file out with CRLF (core.autocrlf=true); only a bare CR is wrong
        self.assertNotIn(b"\r", raw.replace(b"\r\n", b""))
        text = raw.decode("ascii")
        self.assertIn("function StaleLogs(", text)
        self.assertIn('LogCheck "$finalLogs\\error.log" $Out $sessionStart', text)
        self.assertIn("logs older than session start", text)
        self.assertIn("$m.Groups[1].Value.Trim()", text)

    def test_parses_in_every_powershell(self) -> None:
        hosts = _ps_hosts()
        if not hosts:
            self.skipTest("no PowerShell on PATH")
        cmd = ("$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
               f"'{SESSION_PS1}',[ref]$t,[ref]$e);$e.Count")
        for name, exe in hosts:
            with self.subTest(host=name):
                r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd],
                                   capture_output=True, text=True)
                self.assertEqual(r.stdout.strip(), "0", r.stdout + r.stderr)

    def test_fast_profile_pairs_stub_and_local_companion(self) -> None:
        p = json.loads(PROFILES.read_text(encoding="utf-8"))
        self.assertEqual(p["profiles"]["standalone_v105_fast"][0], "mod/dhge_standalone.mod")
        self.assertIn("mod/dhge_companion_fps.mod", p["local_mods"])
        # Workshop companions keep depending on the Workshop item
        src = (ROOT / "tools" / "build_companion_submods.py").read_text(encoding="utf-8")
        self.assertEqual(src.count('dependencies={{\n\t"Darkest Hour: Shattered Dawn"\n}}'), 4)


class StaleLogGate(SandboxBase):
    def _session(self, exe: str, name: str, *, stale: tuple[str, ...] = (), pre_logs_final: bool = False,
                 drop_started: bool = False) -> tuple[str, Path]:
        root = self.tmp / name
        user = _user(root, f'name="{STUB_NAME}"\n')
        # logs of an "earlier launch" are on disk before start; fresh ones are rewritten after it
        for n, body in (("error.log", FIXTURE.read_bytes()), ("game.log", GAME_LOG_OK.encode("utf-8"))):
            (user / "logs" / n).write_bytes(body)
        self.ok(self.run_ps(exe, SESSION_PS1, root, "start", "s1"))
        out = root / "runs" / "s1"
        old = time.time() - 3600
        for n, body in (("error.log", FIXTURE.read_bytes()), ("game.log", GAME_LOG_OK.encode("utf-8"))):
            p = user / "logs" / n
            if n in stale:
                os.utime(p, (old, old))
            else:
                p.write_bytes(body)
        if pre_logs_final:
            (out / "logs_final").mkdir()
            (out / "logs_final" / "error.log").write_bytes(FIXTURE.read_bytes())
        if drop_started:
            sj = out / "session.json"
            d = json.loads(sj.read_text(encoding="utf-8"))
            del d["started"]
            sj.write_text(json.dumps(d), encoding="utf-8")
        stdout = self.ok(self.run_ps(exe, SESSION_PS1, root, "restore", "s1"))
        verdict = (out / "log_check.txt").read_text(encoding="utf-8").strip()
        self.assertIn(f"log check: {verdict}", stdout)
        self.assertFalse((root / "runs" / "ACTIVE_SESSION.txt").exists())
        self.assertIn("mod/x.mod", (user / "dlc_load.json").read_text(encoding="utf-8"))
        return verdict, out

    def test_both_logs_stale(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                verdict, out = self._session(exe, f"both_{name}", stale=("error.log", "game.log"))
                self.assertTrue(verdict.startswith(STALE), verdict)
                self.assertIn("error.log written", verdict)
                self.assertIn("game.log written", verdict)
                self.assertIn("session started", verdict)
                self.assertFalse((out / "log_check.json").exists(), "hoi4_log.py must not run on stale logs")

    def test_only_game_log_stale_with_logs_final_present(self) -> None:
        name, exe = self.hosts[0]
        verdict, out = self._session(exe, f"game_{name}", stale=("game.log",), pre_logs_final=True)
        self.assertTrue(verdict.startswith(STALE), verdict)
        self.assertIn("game.log written", verdict)
        self.assertNotIn("error.log written", verdict)
        self.assertTrue((out / "logs_final" / "logs" / "error.log").exists())

    def test_fresh_logs_still_pass(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                verdict, out = self._session(exe, f"fresh_{name}")
                self.assertTrue(verdict.startswith("PASS log check logs_final/error.log"), verdict)
                self.assertTrue(json.loads((out / "log_check.json").read_text(encoding="utf-8"))["ok"])

    def test_unknown_session_start_is_error(self) -> None:
        name, exe = self.hosts[0]
        verdict, _ = self._session(exe, f"nostart_{name}", drop_started=True)
        self.assertTrue(verdict.startswith("ERROR log check skipped: logs older than session start "
                                           "(session start unknown"), verdict)


class CompanionDependency(SandboxBase):
    def _repo(self, name: str, dependency: str, release_stub: str | None = None) -> tuple[Path, Path, Path]:
        """Fake repo with a copy of the script, its own profiles.json, mod/descriptor.mod and a companion."""
        repo = self.tmp / name / "repo"
        h = repo / "tests" / "harness"
        h.mkdir(parents=True)
        shutil.copy2(SESSION_PS1, h / "hoi4_session.ps1")
        for n in ("hoi4_log.py", "startup_log_allowlist.json"):
            shutil.copy2(HARNESS / n, h / n)
        (repo / "mod").mkdir()
        (repo / "mod" / "descriptor.mod").write_text(f'version="6.3.0"\nname="{WS_NAME}"\n', encoding="utf-8")
        if release_stub is not None:
            (repo / "release_standalone").mkdir()
            (repo / "release_standalone" / "dhge_standalone.mod").write_text(
                f'version="6.3.0"\nname="{release_stub}"\n', encoding="utf-8")
        comp = self.tmp / name / "companion"
        comp.mkdir()
        (comp / "descriptor.mod").write_bytes((COMPANION % dependency).encode("utf-8"))
        profiles = {
            "workshop": str(self.tmp / name / "workshop").replace("\\", "/"),
            "workshop_mods": {},
            "local_mods": {"mod/dhge_companion_fps.mod": str(comp).replace("\\", "/")},
            "profiles": {"fast": ["mod/dhge_standalone.mod", "mod/dhge_companion_fps.mod"],
                         "comp_only": ["mod/dhge_companion_fps.mod"]},
        }
        (h / "profiles.json").write_text(json.dumps(profiles, indent=2), encoding="utf-8")
        return h / "hoi4_session.ps1", self.tmp / name / "sb", comp

    def _created(self, exe: str, script: Path, root: Path, profile: str) -> tuple[str, str]:
        dry = self.ok(self.run_ps(exe, script, root, "start", "c1", "-DryRun", profile=profile))
        self.ok(self.run_ps(exe, script, root, "start", "c1", profile=profile))
        target = root / "user" / "mod" / "dhge_companion_fps.mod"
        text = target.read_bytes().decode("utf-8")
        restore = self.ok(self.run_ps(exe, script, root, "restore", "c1"))
        self.assertIn("removed descriptor", restore)
        self.assertFalse(target.exists())
        return dry, text

    def test_dependency_points_at_the_stub(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                script, root, comp = self._repo(f"stub_{name}", WS_NAME)
                comp_before = (comp / "descriptor.mod").read_bytes()
                _user(root, f'version="6.3.0"\nname="{STUB_NAME}"\npath="D:/x"\n')
                dry, text = self._created(exe, script, root, "fast")
                self.assertIn(f"dependency -> '{STUB_NAME}'", dry)
                self.assertIn(f'dependencies={{\n\t"{STUB_NAME}"\n\t"Other Mod"\n}}', text)
                self.assertNotIn(f'"{WS_NAME}"', text)
                self.assertIn("name=\"Darkest Hour: Shattered Dawn \u2014 Colored Railways & FPS Map\"", text)
                self.assertTrue(text.endswith(f'path="{comp.as_posix()}"\n'), text)
                self.assertEqual((comp / "descriptor.mod").read_bytes(), comp_before)

    def test_untrimmed_other_case_dependency_is_rewritten(self) -> None:
        name, exe = self.hosts[0]
        script, root, _ = self._repo(f"case_{name}", " " + WS_NAME.lower() + " ")
        _user(root, f'name="{STUB_NAME}"\n')
        _, text = self._created(exe, script, root, "fast")
        self.assertIn(f'\t"{STUB_NAME}"\n\t"Other Mod"', text)

    def test_falls_back_to_release_stub_name(self) -> None:
        name, exe = self.hosts[0]
        other = WS_NAME + " (release copy)"
        script, root, _ = self._repo(f"rel_{name}", WS_NAME, release_stub=other)
        _user(root, 'version="6.3.0"\npath="D:/x"\n')  # the user's stub has no name=
        dry, text = self._created(exe, script, root, "fast")
        self.assertIn(f"dependency -> '{other}'", dry)
        self.assertIn(f'\t"{other}"\n', text)

    def test_without_the_stub_the_dependency_stays(self) -> None:
        name, exe = self.hosts[0]
        script, root, comp = self._repo(f"nostub_{name}", WS_NAME)
        _user(root, None)
        dry, text = self._created(exe, script, root, "comp_only")
        self.assertNotIn("dependency ->", dry)
        self.assertEqual(text, (comp / "descriptor.mod").read_text(encoding="utf-8").rstrip()
                         + f'\npath="{comp.as_posix()}"\n')

    def test_existing_companion_with_workshop_dependency_is_refused(self) -> None:
        name, exe = self.hosts[0]
        script, root, comp = self._repo(f"exist_{name}", WS_NAME)
        _user(root, f'name="{STUB_NAME}"\n')
        mine = root / "user" / "mod" / "dhge_companion_fps.mod"
        before = (COMPANION % WS_NAME).encode("utf-8")
        mine.write_bytes(before)
        r = self.run_ps(exe, script, root, "start", "e1", "-DryRun", profile="fast")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("depends on the Workshop name", r.stdout + r.stderr)
        self.assertEqual(mine.read_bytes(), before)  # the user's own file is never rewritten

    def test_existing_companion_on_the_stub_is_used(self) -> None:
        name, exe = self.hosts[0]
        script, root, _ = self._repo(f"existok_{name}", WS_NAME)
        _user(root, f'name="{STUB_NAME}"\n')
        (root / "user" / "mod" / "dhge_companion_fps.mod").write_bytes((COMPANION % STUB_NAME).encode("utf-8"))
        dry = self.ok(self.run_ps(exe, script, root, "start", "e2", "-DryRun", profile="fast"))
        self.assertIn("use     mod/dhge_companion_fps.mod", dry)

    def test_real_fast_profile(self) -> None:
        p = json.loads(PROFILES.read_text(encoding="utf-8"))
        comp = Path(p["local_mods"]["mod/dhge_companion_fps.mod"])
        if not (comp / "descriptor.mod").is_file():
            self.skipTest(f"companion not built at {comp} (python tools/build_companion_submods.py)")
        name, exe = self.hosts[0]
        root = self.tmp / f"real_{name}"
        _user(root, f'version="6.3.0"\nname="{STUB_NAME}"\npath="D:/x"\n')
        dry = self.ok(self.run_ps(exe, SESSION_PS1, root, "start", "r1", "-DryRun", profile="standalone_v105_fast"))
        self.assertIn(f"dependency -> '{STUB_NAME}'", dry)
        self.ok(self.run_ps(exe, SESSION_PS1, root, "start", "r1", profile="standalone_v105_fast"))
        text = (root / "user" / "mod" / "dhge_companion_fps.mod").read_text(encoding="utf-8")
        self.assertIn(f'\t"{STUB_NAME}"\n', text)
        self.assertNotIn(f'"{WS_NAME}"\n', text)
        self.ok(self.run_ps(exe, SESSION_PS1, root, "restore", "r1"))


class TrimmedNames(SandboxBase):
    def test_trailing_space_is_still_a_duplicate(self) -> None:
        for name, exe in self.hosts:
            with self.subTest(host=name):
                root = self.tmp / f"trim_{name}"
                user = _user(root, f'name="{WS_NAME}  "\n')
                (user / "mod" / "ugc_3849924516.mod").write_bytes(
                    b"\xef\xbb\xbf" + f'name=" {WS_NAME.upper()}"\r\nremote_file_id="3849924516"\r\n'.encode())
                r = self.run_ps(exe, SESSION_PS1, root, "start", "t1", "-DryRun")
                self.assertNotEqual(r.returncode, 0, r.stdout)
                self.assertIn("duplicate mod name", r.stdout + r.stderr)
                st = self.ok(self.run_ps(exe, SESSION_PS1, root, "status", "t1"))
                self.assertIn("WARNING", st)
                self.assertIn("mod/ugc_3849924516.mod", st)


if __name__ == "__main__":
    unittest.main(verbosity=2)
