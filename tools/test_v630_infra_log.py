"""v6.3.0 infra: startup error.log gate (tests/harness/hoi4_log.py check + startup_log_allowlist.json).

    python -X utf8 tools/test_v630_infra_log.py

The clean v6.2.1 startup log (87 lines) must pass; a copy with one extra line, one line too many of an
allowed kind, or a runtime line must fail; an empty or cut-off copy (an entry below its min_count: the
DH font block, or the two DHGE context_type lines that end startup) must give an ERROR verdict and exit 2,
and so must a log whose game.log lacks the [no_game_date] "Resetting game" line (the game never finished
loading) or has no game.log at all. The session test runs hoi4_session.ps1 start/restore in its
-SandboxRoot mode (dummy exe, fake user folder) under Windows PowerShell 5.1 and pwsh 7 when present.
Nothing here starts the game.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "tests" / "harness"
LOG_PY = HARNESS / "hoi4_log.py"
SESSION_PS1 = HARNESS / "hoi4_session.ps1"
ALLOWLIST = HARNESS / "startup_log_allowlist.json"
FIXTURE = HARNESS / "fixtures" / "v630_v621_startup_error_log.txt"
REF_RUN = ROOT / "tests" / "runs" / "20261218_v621items"
REF_LOGS = [REF_RUN / d / "error.log" for d in ("logs_1950", "logs_1946", "logs_final")]

_spec = importlib.util.spec_from_file_location("hoi4_log_v630", LOG_PY)
assert _spec is not None and _spec.loader is not None, LOG_PY
hoi4_log = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hoi4_log)

EXTRA_STARTUP = '[23:10:26][no_game_date]: Error: "Unexpected token: foo, near line: 9" in file: "common/ideas/DHGE_x.txt" near line: 9'
EXTRA_FONT = "[23:10:20][no_game_date]: base (16) in 'gfx/fonts/Arial_16.fnt' does not match previous fontfiles in font 'hoi_99'"
RUNTIME = "[23:30:39][1950.01.01.12]: common/ai_strategy/_FACTION_Allies.txt:628: faction_leader: invalid event target: faction_leader"
OTHER_MOD = "[23:10:16][no_game_date]: Invalid supported_version in  file: mod/ugc_{}.mod line: 10"
# The first lines of the reference game.log (tests/runs/20261218_v621items/logs_1950/game.log).
GAME_LOG_HEAD = ("[23:10:17][no_game_date]: 4497 defines loaded\r\n"
                 "[23:10:27][no_game_date]: Loaded 16939 provinces.\r\n")
GAME_LOG_OK = GAME_LOG_HEAD + ("[23:10:31][no_game_date]: Resetting game\r\n"
                               "[23:10:33][1933.01.01.12]: Executing History from -1.1.1.1 to  2.1.1.1\r\n")
# Lines per entry in the clean v6.2.1 startup log (the fixture and the three reference runs).
FIXTURE_COUNTS = {
    "dh_font_lineheight": 38,
    "dh_font_base": 46,
    "other_mod_supported_version": 1,
    "dhge_diplomatic_action_context_type": 2,
    "engine_ai_invalid_command": 0,
    "engine_dropped_command": 0,
}

# hoi4_session.ps1 sandbox runs need Windows: tasklist, Get-Process hoi4, backslash paths and Start-Process
# of a dummy .exe. GitHub's ubuntu runners ship pwsh, so a PowerShell on PATH is not enough.
WINDOWS_ONLY = unittest.skipUnless(os.name == "nt", "hoi4_session.ps1 sandbox runs are Windows-only")


def _ps_hosts():
    hosts = []
    for name in ("powershell", "pwsh"):
        exe = shutil.which(name)
        if exe:
            hosts.append((name, exe))
    return hosts


def _hoi4_running():
    if not shutil.which("tasklist"):
        return False
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq hoi4.exe", "/NH"], capture_output=True)
    return b"hoi4.exe" in out.stdout.lower()


class LogGateBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v630_log_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        # Every log written into tmp shares this game.log, which says loading finished.
        (self.tmp / "game.log").write_bytes(GAME_LOG_OK.encode("utf-8"))

    def write_log(self, extra_lines=(), name="error.log"):
        text = FIXTURE.read_bytes().decode("utf-8")
        if extra_lines:
            text += "".join(l + "\r\n" for l in extra_lines)
        p = self.tmp / name
        p.write_bytes(text.encode("utf-8"))
        return p

    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(LOG_PY), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")


class AllowlistTests(unittest.TestCase):
    def test_allowlist_shape_matches_brief(self):
        entries = hoi4_log.load_allowlist(str(ALLOWLIST))
        self.assertEqual({e["id"] for e in entries}, set(FIXTURE_COUNTS))
        limits = {e["id"]: (e["min_count"], e["max_count"]) for e in entries}
        # The DH font block must be there at all; its exact size may change with a DH update, so only the
        # maximum is pinned to the reference counts.
        self.assertEqual(limits["dh_font_lineheight"], (1, 38))
        self.assertEqual(limits["dh_font_base"], (1, 46))
        # Other subscribed Workshop mods vary per user; up to 10 of their descriptor warnings are noise.
        self.assertEqual(limits["other_mod_supported_version"], (0, 10))
        # The two context_type errors are the last startup lines: both are required, so any cut is caught.
        self.assertEqual(limits["dhge_diplomatic_action_context_type"], (2, 2))
        _entries, marker = hoi4_log.load_config(str(ALLOWLIST))
        self.assertEqual((marker["file"], marker["regex"]), ("game.log", "Resetting game"))
        owners = {e["id"]: e["owner"] for e in entries}
        self.assertEqual(owners["dh_font_lineheight"], "DH base")
        self.assertEqual(owners["dh_font_base"], "DH base")
        self.assertEqual(owners["other_mod_supported_version"], "other mod")
        self.assertEqual(owners["dhge_diplomatic_action_context_type"], "DHGE known")
        raw = json.loads(ALLOWLIST.read_text(encoding="utf-8-sig"))
        for e in raw["entries"]:
            self.assertTrue(e["reason"].strip(), e["id"])

    def test_bad_allowlists_refused(self):
        good = json.loads(ALLOWLIST.read_text(encoding="utf-8-sig"))
        tmp = Path(tempfile.mkdtemp(prefix="v630_al_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        cases = {
            "owner": lambda e: e.__setitem__("owner", "someone"),
            "count": lambda e: e.__setitem__("max_count", -1),
            "bool": lambda e: e.__setitem__("max_count", True),
            "min_negative": lambda e: e.__setitem__("min_count", -1),
            "min_over_max": lambda e: e.__setitem__("min_count", e["max_count"] + 1),
            "min_bool": lambda e: e.__setitem__("min_count", True),
            "regex": lambda e: e.__setitem__("regex", "(["),
            "reason": lambda e: e.__setitem__("reason", " "),
            "phase": lambda e: e.__setitem__("phase", "later"),
        }
        for key, mutate in cases.items():
            data = json.loads(json.dumps(good))
            mutate(data["entries"][0])
            p = tmp / f"{key}.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(key=key), self.assertRaises(hoi4_log.CheckError):
                hoi4_log.load_allowlist(str(p))
        marker_cases = {
            "marker_not_object": lambda d: d.__setitem__("load_complete", "game.log"),
            "marker_path": lambda d: d["load_complete"].__setitem__("file", "logs/game.log"),
            "marker_regex": lambda d: d["load_complete"].__setitem__("regex", "(["),
            "marker_empty_regex": lambda d: d["load_complete"].__setitem__("regex", ""),
            "marker_reason": lambda d: d["load_complete"].pop("reason"),
        }
        for key, mutate in marker_cases.items():
            data = json.loads(json.dumps(good))
            mutate(data)
            p = tmp / f"{key}.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(key=key), self.assertRaises(hoi4_log.CheckError):
                hoi4_log.load_config(str(p))


class CheckTests(LogGateBase):
    def test_fixture_is_the_reference_log(self):
        self.assertEqual(len(FIXTURE.read_bytes().decode("utf-8").splitlines()), 87)

    @unittest.skipUnless(all(p.exists() for p in REF_LOGS), "reference run logs not present (tests/runs is local only)")
    def test_three_reference_logs_pass(self):
        for log in REF_LOGS:
            with self.subTest(log=log.parent.name):
                r = self.cli("check", log)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
                res = hoi4_log.check(str(log), str(ALLOWLIST))
                self.assertEqual((res["startup_lines"], res["runtime_lines"]), (87, 0))
                self.assertEqual({e["id"]: e["count"] for e in res["entries"]}, FIXTURE_COUNTS)

    def test_fixture_passes_and_writes_report(self):
        out = self.tmp / "report.json"
        r = self.cli("check", self.write_log(), "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["unmatched"], [])
        self.assertEqual(rep["verdict"], r.stdout.splitlines()[0])
        # The phase comes from the date alone, so the verdict names the lines by date, not "startup".
        self.assertTrue(rep["verdict"].startswith(
            f"PASS log check {self.tmp.name}/error.log: 87 [no_game_date] lines all allowlisted, 0 runtime lines"),
            rep["verdict"])

    def test_game_log_without_a_marker_in_the_allowlist_is_error(self):
        data = json.loads(ALLOWLIST.read_text(encoding="utf-8-sig"))
        del data["load_complete"]
        al = self.tmp / "no_marker.json"
        al.write_text(json.dumps(data), encoding="utf-8")
        log = self.write_log()
        # Without --game-log the allowlist simply has no load check: PASS on the clean log.
        r = self.cli("check", log, "--allowlist", al)
        self.assertEqual(r.returncode, 0, r.stdout)
        # Asked for a load check the allowlist cannot make: ERROR, not a silent PASS.
        r = self.cli("check", log, "--allowlist", al, "--game-log", self.tmp / "game.log")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertTrue(r.stdout.startswith("ERROR log check could not run: --game-log given, but allowlist "), r.stdout)
        self.assertIn("has no load_complete", r.stdout)

    def test_fixture_counts(self):
        res = hoi4_log.check(str(self.write_log()), str(ALLOWLIST))
        self.assertEqual({e["id"]: e["count"] for e in res["entries"]}, FIXTURE_COUNTS)
        self.assertFalse(res["incomplete"])
        self.assertEqual(res["under_min"], [])

    def test_empty_log_is_error_not_pass(self):
        for name, body in (("empty.log", b""), ("blank.log", b"\r\n\r\n")):
            with self.subTest(log=name):
                p = self.tmp / name
                p.write_bytes(body)
                out = self.tmp / f"{name}.json"
                r = self.cli("check", p, "--out", out)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertTrue(r.stdout.startswith("ERROR log check "), r.stdout)
                self.assertIn(f"{name}: log looks empty (0 [no_game_date] lines, 0 runtime lines; below min_count:",
                              r.stdout.splitlines()[0])
                self.assertIn("under min_count dh_font_lineheight (DH base): 0 < 1\n", r.stdout)
                self.assertIn("under min_count dh_font_base (DH base): 0 < 1\n", r.stdout)
                self.assertIn("under min_count dhge_diplomatic_action_context_type (DHGE known): 0 < 2\n", r.stdout)
                rep = json.loads(out.read_text(encoding="utf-8"))
                self.assertFalse(rep["ok"])
                self.assertTrue(rep["incomplete"])
                self.assertEqual({u["id"] for u in rep["under_min"]},
                                 {"dh_font_lineheight", "dh_font_base", "dhge_diplomatic_action_context_type"})
                self.assertEqual(rep["load_complete"]["status"], "found")

    def test_cut_off_log_is_error_not_pass(self):
        lines = FIXTURE.read_bytes().decode("utf-8").splitlines(keepends=True)
        # Lines 2-85 are the DH font block, logged in the first seconds; 86-87 are the last startup lines.
        self.assertEqual(sum("does not match previous fontfiles" in l for l in lines[1:85]), 84)
        self.assertTrue(all("context_type" in l for l in lines[85:87]))
        for keep in (1, 40, 84, 85, 86):
            with self.subTest(keep=keep):
                p = self.tmp / f"cut_{keep}.log"
                p.write_bytes("".join(lines[:keep]).encode("utf-8"))
                r = self.cli("check", p)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertTrue(r.stdout.startswith(f"ERROR log check {self.tmp.name}/cut_{keep}.log: log looks cut off ("),
                                r.stdout)
                self.assertIn(f"({keep} [no_game_date] lines, 0 runtime lines;", r.stdout.splitlines()[0])
                ctx = 1 if keep == 86 else 0
                self.assertIn(f"dhge_diplomatic_action_context_type {ctx} < 2)", r.stdout.splitlines()[0])
        # A count between 1 and min_count gets its own hint, not the empty-log story.
        r = self.cli("check", self.tmp / "cut_86.log")
        self.assertIn("under min_count dhge_diplomatic_action_context_type (DHGE known): 1 < 2 (partly there:", r.stdout)
        r = self.cli("check", self.tmp / "cut_85.log")
        self.assertIn("under min_count dhge_diplomatic_action_context_type (DHGE known): 0 < 2 (absent:", r.stdout)
        # Only the font block, without the descriptor line in front (the review's lines 2-85 probe).
        p = self.tmp / "fonts_only.log"
        p.write_bytes("".join(lines[1:85]).encode("utf-8"))
        self.assertEqual(self.cli("check", p).returncode, 2)
        # A cut-off log that also carries a new error is still an ERROR first: the log cannot be trusted.
        p = self.tmp / "cut_extra.log"
        p.write_bytes(("".join(lines[:40]) + EXTRA_STARTUP + "\r\n").encode("utf-8"))
        r = self.cli("check", p)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("unmatched  line 41", r.stdout)

    def test_fewer_font_lines_after_a_dh_update_still_pass(self):
        lines = FIXTURE.read_bytes().decode("utf-8").splitlines(keepends=True)
        drop = next(i for i, l in enumerate(lines) if "lineHeight (" in l)
        p = self.tmp / "dh_fixed_a_font.log"
        p.write_bytes("".join(lines[:drop] + lines[drop + 1:]).encode("utf-8"))
        r = self.cli("check", p)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_unfinished_startup_is_error(self):
        log = self.write_log()
        cases = {
            # The game died during loading: game.log stops before the marker.
            "no_marker": (GAME_LOG_HEAD, 'startup did not finish: no "Resetting game" line in game.log',
                          "load marker missing: no \"Resetting game\" [no_game_date] line in "),
            # A 'Resetting game' at a game date (loading a save) is not the startup marker.
            "marker_at_game_date": (GAME_LOG_HEAD + "[23:11:29][1933.01.01.12]: Resetting game\r\n",
                                    'startup did not finish: no "Resetting game" line in game.log', None),
            "empty_game_log": ("", 'startup did not finish: no "Resetting game" line in game.log', None),
        }
        for key, (body, why, detail) in cases.items():
            with self.subTest(case=key):
                (self.tmp / "game.log").write_bytes(body.encode("utf-8"))
                out = self.tmp / f"{key}.json"
                r = self.cli("check", log, "--out", out)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(r.stdout.splitlines()[0],
                                 f"ERROR log check {self.tmp.name}/error.log: {why} (87 [no_game_date] lines, 0 runtime lines)")
                if detail:
                    self.assertIn(detail, r.stdout)
                rep = json.loads(out.read_text(encoding="utf-8"))
                self.assertTrue(rep["incomplete"])
                self.assertFalse(rep["ok"])
                self.assertEqual(rep["under_min"], [])
                self.assertEqual(rep["load_complete"]["status"], "missing")
        (self.tmp / "game.log").unlink()
        r = self.cli("check", log)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("cannot confirm startup finished: no game.log next to the log", r.stdout.splitlines()[0])
        self.assertIn("(pass --game-log)", r.stdout)
        # --game-log points at a game.log kept elsewhere.
        other = self.tmp / "elsewhere"
        other.mkdir()
        (other / "game.log").write_bytes(GAME_LOG_OK.encode("utf-8"))
        r = self.cli("check", log, "--game-log", other / "game.log")
        self.assertEqual(r.returncode, 0, r.stdout)
        res = hoi4_log.check(str(log), str(ALLOWLIST), game_log=str(other / "game.log"))
        self.assertEqual((res["load_complete"]["status"], res["load_complete"]["line"]), ("found", 3))
        # Both problems at once are both named.
        cut = self.tmp / "cut.log"
        cut.write_bytes("".join(FIXTURE.read_bytes().decode("utf-8").splitlines(keepends=True)[:40]).encode("utf-8"))
        (self.tmp / "game.log").write_bytes(GAME_LOG_HEAD.encode("utf-8"))
        first = self.cli("check", cut).stdout.splitlines()[0]
        self.assertIn(": log looks cut off; startup did not finish:", first)

    def test_other_mod_descriptors_up_to_ten(self):
        nine_more = [OTHER_MOD.format(1000 + i) for i in range(9)]
        r = self.cli("check", self.write_log(nine_more))
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.cli("check", self.write_log(nine_more + [OTHER_MOD.format(2000)], name="eleven.log"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("over max_count  other_mod_supported_version (other mod): 11 > 10", r.stdout)

    def test_one_extra_error_fails(self):
        out = self.tmp / "report.json"
        r = self.cli("check", self.write_log([EXTRA_STARTUP]), "--out", out)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout)
        self.assertIn("Unexpected token: foo", r.stdout)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["unmatched_count"], 1)
        self.assertEqual(rep["unmatched"][0]["line"], 88)

    def test_extra_allowed_kind_over_max_fails(self):
        r = self.cli("check", self.write_log([EXTRA_FONT]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("over max_count  dh_font_base (DH base): 47 > 46", r.stdout)

    def test_runtime_line_fails_unless_startup_only(self):
        log = self.write_log([RUNTIME])
        r = self.cli("check", log)
        self.assertEqual(r.returncode, 1)
        self.assertIn("1 runtime lines not allowed", r.stdout.splitlines()[0])
        self.assertIn("[1950.01.01.12]", r.stdout)
        r2 = self.cli("check", log, "--startup-only")
        self.assertEqual(r2.returncode, 0, r2.stdout)
        self.assertIn("1 runtime lines (ignored, --startup-only)", r2.stdout)

    def test_runtime_entry_allows_runtime_line(self):
        data = json.loads(ALLOWLIST.read_text(encoding="utf-8-sig"))
        data["entries"].append({"id": "rt", "regex": r"common/ai_strategy/_FACTION_Allies\.txt:628: .*",
                                "max_count": 1, "reason": "test", "owner": "DHGE known", "phase": "runtime"})
        al = self.tmp / "al.json"
        al.write_text(json.dumps(data), encoding="utf-8")
        log = self.write_log([RUNTIME])
        self.assertEqual(self.cli("check", log, "--allowlist", al).returncode, 0)
        log2 = self.write_log([RUNTIME, RUNTIME], name="two.log")
        self.assertEqual(self.cli("check", log2, "--allowlist", al).returncode, 1)

    def test_prefix_forms_and_continuations(self):
        self.assertEqual(hoi4_log.split_line("[01:02:03][no_game_date][persistent.cpp:48]: Error: x"),
                         (True, "no_game_date", "Error: x"))
        self.assertEqual(hoi4_log.split_line("[01:02:03][1936.01.01.12]: msg"), (True, "1936.01.01.12", "msg"))
        self.assertEqual(hoi4_log.split_line("[01:02:03][effect.cpp:9]: msg"), (True, None, "msg"))
        self.assertEqual(hoi4_log.split_line("plain text"), (False, None, "plain text"))
        p = self.tmp / "c.log"
        p.write_bytes(b"[01:02:03][no_game_date]: a\r\n  cont\r\n\r\n[01:02:04][1936.1.1.1]: b\r\nmore\r\n"
                      b"[01:02:05][x.cpp:1]: c\r\n")
        got = [(no, phase) for no, phase, _d, _m in hoi4_log.read_log(str(p))]
        self.assertEqual(got, [(1, "startup"), (2, "startup"), (4, "runtime"), (5, "runtime"), (6, "runtime")])

    def test_missing_log_is_exit_2(self):
        r = self.cli("check", self.tmp / "nope.log")
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stdout.startswith("ERROR "), r.stdout)

    def test_summary_and_diff_still_work(self):
        log = self.write_log()
        r = self.cli("summary", log)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.splitlines()[0])["lines"], 87)
        r = self.cli("diff", log, self.write_log([EXTRA_STARTUP], name="b.log"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.splitlines()[0])["new_lines"], 1)


class SessionScriptTests(LogGateBase):
    def test_static_hook(self):
        text = SESSION_PS1.read_text(encoding="utf-8-sig")
        self.assertTrue(text.isascii())
        self.assertIn("[switch]$EnablePerfAccel", text)
        self.assertIn("function LogCheck(", text)
        self.assertIn("'check', $log, '--out', \"$out\\log_check.json\"", text)
        self.assertIn('"$out\\log_check.txt"', text)
        restore = text.split("'restore' {", 1)[1]
        self.assertLess(restore.index("Remove-Item -LiteralPath $Active"), restore.index("LogCheck "))
        self.assertNotIn("2>&1", text.split("function LogCheck(", 1)[1].split("function SessionDir", 1)[0])

    def test_parses_in_every_powershell(self):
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

    def _sandbox(self, host_exe, session, user_log_text, pre_logs_final=None):
        root = self.tmp / f"sb_{session}"
        user = root / "user"
        (user / "mod").mkdir(parents=True)
        (user / "save games").mkdir()
        (user / "logs").mkdir()
        (user / "dlc_load.json").write_text('{"enabled_mods":["mod/x.mod"],"disabled_dlcs":[]}', encoding="utf-8")
        for n in ("continue_game.json", "settings.txt", "pdx_settings.txt", "gameplaysettings.txt"):
            (user / n).write_text(f"{n} original\n", encoding="utf-8")
        (user / "mod" / "dhge_standalone.mod").write_text('name="x"\n', encoding="utf-8")
        (user / "save games" / "a.hoi4").write_bytes(b"save")
        base = [host_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SESSION_PS1)]
        common = ["-Session", session, "-SandboxRoot", str(root)]
        r = subprocess.run(base + ["-Mode", "start", "-Profile", "standalone_v105", "-MinFreeGB", "0"] + common,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (user / "logs" / "error.log").write_bytes(user_log_text.encode("utf-8"))
        (user / "logs" / "game.log").write_bytes(GAME_LOG_OK.encode("utf-8"))
        out = root / "runs" / session
        if pre_logs_final:
            (out / "logs_final").mkdir()
            (out / "logs_final" / "error.log").write_bytes(pre_logs_final.encode("utf-8"))
        r = subprocess.run(base + ["-Mode", "restore"] + common,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((root / "runs" / "ACTIVE_SESSION.txt").exists())
        self.assertTrue((out / "restore_report.txt").exists())
        self.assertIn("mod/x.mod", (user / "dlc_load.json").read_text(encoding="utf-8"))
        verdict = (out / "log_check.txt").read_text(encoding="utf-8").strip()
        self.assertIn(f"log check: {verdict}", r.stdout)
        report = json.loads((out / "log_check.json").read_text(encoding="utf-8"))
        return verdict, report

    @WINDOWS_ONLY
    def test_restore_writes_log_check(self):
        hosts = _ps_hosts()
        if not hosts:
            self.skipTest("no PowerShell on PATH")
        if _hoi4_running():
            self.skipTest("hoi4 is running; the session script refuses to start or restore")
        clean = FIXTURE.read_bytes().decode("utf-8")
        bad = clean + EXTRA_STARTUP + "\r\n"
        for name, exe in hosts:
            with self.subTest(host=name, log="clean"):
                verdict, report = self._sandbox(exe, f"{name}_clean", clean)
                self.assertTrue(verdict.startswith("PASS log check logs_final/error.log"), verdict)
                self.assertTrue(report["ok"])
            with self.subTest(host=name, log="extra error, logs_final already there"):
                verdict, report = self._sandbox(exe, f"{name}_bad", bad, pre_logs_final=clean)
                self.assertTrue(verdict.startswith("FAIL log check logs/error.log"), verdict)
                self.assertEqual(report["unmatched_count"], 1)
            with self.subTest(host=name, log="empty"):
                verdict, report = self._sandbox(exe, f"{name}_empty", "")
                self.assertTrue(verdict.startswith("ERROR log check logs_final/error.log: log looks empty"), verdict)
                self.assertTrue(report["incomplete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
