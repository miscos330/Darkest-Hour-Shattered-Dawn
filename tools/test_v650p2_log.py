"""Ensure unrelated runtime noise cannot crowd failures out of the log report."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CHECKER = Path(__file__).resolve().parents[1] / "tests/harness/hoi4_log.py"
RUNTIME = "[01:00:00][1941.06.22.01][effect.cpp:7]: "
NOISE = RUNTIME + "known\n"


class FullLogReport(unittest.TestCase):
    def check(self, lines, *flags, limit=2000, expected=1):
        with TemporaryDirectory() as folder:
            log, rules, report = (Path(folder) / n for n in ("error.log", "rules.json", "report.json"))
            log.write_text(lines, encoding="utf-8")
            rules.write_text(json.dumps({"entries": [{
                "id": "noise", "phase": "runtime", "owner": "engine", "regex": "known",
                "max_count": limit, "reason": "fixture"
            }]}), encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(CHECKER), "check", str(log),
                                     "--allowlist", str(rules), "--out", str(report), *flags],
                                    capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(result.stdout.splitlines()[0], data["verdict"])
            self.assertEqual(data["ok"], expected == 0)
            return data, result.stdout

    def test_late_failures_keep_order_line_numbers_dates_and_continuations(self):
        report, out = self.check(NOISE * 499 + RUNTIME + "first\n" + NOISE * 400 +
                                 RUNTIME + "again\n\ncontinued\n[02:03:04][lua.cpp:3]: again\n")
        self.assertEqual(report["runtime_lines"], 903)
        self.assertEqual(report["entries"][0]["count"], 899)
        self.assertEqual(len(report["runtime"]), 500)
        self.assertEqual(report["runtime"][-1], report["runtime_failing"][0])
        self.assertEqual(report["runtime_failing_count"], 4)
        self.assertEqual(report["runtime_failing"], [
            {"line": no, "text": text, "allowed_by": None, "date": date}
            for no, text, date in [(500, "first", "1941.06.22.01"), (901, "again", "1941.06.22.01"),
                                   (903, "continued", "1941.06.22.01"), (904, "again", None)]
        ])
        self.assertEqual(out.count("runtime    line "), 4)
        self.assertIn("line 904", out)

    def test_preview_limit_does_not_limit_failures(self):
        report, out = self.check(NOISE * 500 + (RUNTIME + "bad\n") * 501)
        self.assertEqual(len(report["runtime_failing"]), 501)
        self.assertEqual(report["runtime_failing"][-1]["line"], 1001)
        self.assertEqual(out.count("runtime    line "), 40)
        self.assertIn("461 more runtime lines", out)

    def test_ignored_runtime_still_has_evidence_and_no_cli_failures(self):
        report, out = self.check(NOISE * 500 + RUNTIME + "bad\n", "--startup-only", expected=0)
        self.assertEqual(report["runtime_failing"][0]["line"], 501)
        self.assertNotIn("runtime    line ", out)

    def test_matched_noise_keeps_cap_and_over_max_verdict(self):
        report, out = self.check(NOISE * 501, limit=500)
        self.assertEqual(report["runtime_failing"], [])
        self.assertEqual(len(report["runtime"]), 500)
        self.assertIn("501 > 500", out)
        self.assertEqual(report["over_max"][0]["count"], 501)

    def test_startup_failures_are_complete_too(self):
        report, out = self.check("[01:00:00][no_game_date]: unexpected\n" * 501)
        self.assertEqual(len(report["unmatched"]), report["unmatched_count"])
        self.assertEqual(report["unmatched"][-1]["line"], 501)
        self.assertIn("461 more unmatched lines", out)
