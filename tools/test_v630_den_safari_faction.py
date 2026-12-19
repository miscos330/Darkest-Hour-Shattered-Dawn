"""v6.3.0: GER_Fall_Weserubung.3 (Denmark breaks with Germany) must not fire early or join a faction illegally.

A clean 1933 Germany run logged, on 1940-04-17, a week after Weseruebung,
    events/GER_events.txt:13603: add_to_faction: add_to_faction effect tried to add <Denmark> to
    <United Kingdom> faction while nations are at war

Two faults in one event:
  * The "Denmark cut off from Germany" trigger leg was only `NOT = { DEN = { is_neighbor_of = GER } }`.
    is_neighbor_of counts controlled territory, so it is already true while German troops hold Denmark.
    Historically Denmark stayed a German-run protectorate until Operation Safari on 29 August 1943.
  * As a protectorate Denmark had been pulled into Germany's wars. The faction guard only checked the
    UK and its faction leader, so Denmark was still at war with other Allied members when added.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ROOT / "mod" / "events" / "GER_events.txt"
EVENT_ID = "GER_Fall_Weserubung.3"
# Danish home soil: Sjaelland, Jylland, Fyn, Bornholm, Nordslesvig (all owner = DEN in 1933).
# The Faroes (337) and Greenland stay Danish when Weseruebung comes before a war with Britain.
DEN_HOME_STATES = {37, 99, 1082, 1083, 804}
FAROES = 337
# DH base states are not in mod/history/states; the built package carries the merged set.
STATE_DIRS = (
    ROOT / "mod" / "history" / "states",
    ROOT / "release_standalone" / "ShatteredDawn" / "history" / "states",
)

COMMENT_RE = re.compile(r"#[^\n]*")


def _read(p: Path) -> str:
    return COMMENT_RE.sub("", p.read_text(encoding="utf-8-sig", errors="replace"))


def _match_close(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError(f"unbalanced brace at {open_idx}")


def _blocks(text: str, name: str, start: int = 0, end: int | None = None) -> list[tuple[int, int]]:
    """(open, close) of every `name = {` block in text[start:end]."""
    end = len(text) if end is None else end
    out = []
    for m in re.finditer(rf"(?<![A-Za-z0-9_.@:]){re.escape(name)}\s*=\s*{{", text[start:end]):
        o = start + m.end() - 1
        out.append((o, _match_close(text, o)))
    return out


def _enclosing(text: str, pos: int) -> list[tuple[str, int, int]]:
    """(name, open, close) of every block around pos, innermost first."""
    out = []
    depth = 0
    i = pos
    while i > 0:
        i -= 1
        ch = text[i]
        if ch == "}":
            depth += 1
        elif ch == "{":
            if depth:
                depth -= 1
                continue
            m = re.search(r"([A-Za-z0-9_.@:]+)\s*=\s*$", text[:i])
            out.append((m.group(1) if m else "", i, _match_close(text, i)))
    return out


def _event_block(text: str) -> tuple[int, int]:
    m = re.search(rf"\bid\s*=\s*{re.escape(EVENT_ID)}\s", text)
    if not m:
        raise AssertionError(f"{EVENT_ID} not found in {EVENTS}")
    for name, o, c in _enclosing(text, m.start()):
        if name == "country_event":
            return o, c
    raise AssertionError(f"{EVENT_ID} is not inside a country_event block")


def _limit_of(text: str, if_open: int, if_close: int) -> str:
    """Text of the first-level limit block of an if/else_if."""
    for o, c in _blocks(text, "limit", if_open + 1, if_close):
        # first-level: no other block of the if opens between if_open and this limit
        enclosing = _enclosing(text, o)
        if enclosing and enclosing[0][1] == if_open:
            return text[o:c + 1]
    return ""


class DenSafariFactionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = _read(EVENTS)
        cls.ev_open, cls.ev_close = _event_block(cls.text)
        cls.event = cls.text[cls.ev_open:cls.ev_close + 1]

    def test_cutoff_leg_needs_enemy_presence(self) -> None:
        t = self.text
        trig = _blocks(t, "trigger", self.ev_open + 1, self.ev_close)
        self.assertTrue(trig, "event has no trigger block")
        to, tc = trig[0]
        hits = [m.start() for m in re.finditer(r"\bis_neighbor_of\s*=\s*GER\b", t[to:tc])]
        self.assertTrue(hits, "expected the cut-off leg (is_neighbor_of = GER) in the trigger")
        for rel in hits:
            pos = to + rel
            scope = next((b for b in _enclosing(t, pos) if b[0] == "DEN"), None)
            self.assertIsNotNone(scope, "is_neighbor_of = GER must be checked in DEN scope")
            body = t[scope[1]:scope[2] + 1]
            self.assertRegex(
                body,
                r"controller\s*=\s*{\s*has_war_with\s*=\s*GER\s*}",
                "cut-off leg must also require Germany's enemies to control a Danish or adjacent state; "
                "is_neighbor_of counts controlled territory and is false while Germany occupies Denmark",
            )

    def test_every_faction_join_is_guarded_against_war_with_members(self) -> None:
        t = self.text
        joins = [self.ev_open + m.start() for m in re.finditer(r"\badd_to_faction\s*=\s*DEN\b", self.event)]
        self.assertTrue(joins, "expected add_to_faction = DEN in the event")
        for pos in joins:
            branch = next((b for b in _enclosing(t, pos) if b[0] in {"if", "else_if"}), None)
            self.assertIsNotNone(branch, f"add_to_faction at offset {pos} is not inside an if/else_if")
            limit = _limit_of(t, branch[1], branch[2])
            leader = re.search(r"(ENG|USA)\s*=\s*{[^{}]*has_war_with\s*=\s*GER", limit)
            self.assertIsNotNone(leader, f"faction-join branch must name the faction at war with Germany: {limit}")
            tag = leader.group(1)
            self.assertRegex(limit, r"\bis_in_faction\s*=\s*no\b")
            self.assertRegex(limit, r"\bis_subject\s*=\s*no\b")
            self.assertRegex(limit, rf"NOT\s*=\s*{{\s*has_war_with\s*=\s*{tag}\s*}}")
            self.assertRegex(
                limit,
                rf"NOT\s*=\s*{{\s*any_enemy_country\s*=\s*{{\s*is_in_faction_with\s*=\s*{tag}\s*}}\s*}}",
                f"Denmark must not be at war with any member of {tag}'s faction when it is added",
            )

    def test_wars_from_protectorate_years_end_before_joining(self) -> None:
        first_join = re.search(r"\badd_to_faction\s*=\s*DEN\b", self.event).start()
        peace = re.search(
            r"every_country\s*=\s*{\s*limit\s*=\s*{\s*has_war_with\s*=\s*DEN\s*}\s*white_peace\s*=\s*DEN\s*}",
            self.event,
        )
        self.assertIsNotNone(peace, "Denmark's wars inherited as a German protectorate must be ended")
        self.assertLess(peace.start(), first_join, "the white peace must run before the faction join")
        end_puppet = self.event.find("end_puppet = DEN")
        self.assertNotEqual(end_puppet, -1, "Denmark must be released with end_puppet = DEN")
        self.assertLess(end_puppet, peace.start(), "white peace must follow end_puppet")

    def _cutoff_owned_state_blocks(self) -> list[str]:
        t = self.text
        to, tc = _blocks(t, "trigger", self.ev_open + 1, self.ev_close)[0]
        out = []
        for o, c in _blocks(t, "any_owned_state", to + 1, tc):
            if any(b[0] == "DEN" for b in _enclosing(t, o)):
                out.append(t[o:c + 1])
        return out

    def test_cutoff_leg_limited_to_danish_home_soil(self) -> None:
        blocks = self._cutoff_owned_state_blocks()
        self.assertTrue(blocks, "expected DEN = { any_owned_state = { ... } } in the cut-off leg")
        for body in blocks:
            inner = body[body.index("{") + 1:body.rindex("}")]
            first_or = re.match(r"\s*OR\s*=\s*{([^{}]*)}", inner)
            self.assertIsNotNone(
                first_or,
                "any_owned_state must open with a flat OR of state ids, so a British landing on the Faroes "
                f"or Greenland cannot fire Operation Safari: {body}",
            )
            ids = {int(x) for x in re.findall(r"\bstate\s*=\s*(\d+)", first_or.group(1))}
            self.assertEqual(ids, DEN_HOME_STATES)
            self.assertEqual(re.sub(r"\bstate\s*=\s*\d+|\s", "", first_or.group(1)), "")
            self.assertNotIn(FAROES, ids)

    def test_home_state_ids_are_danish_in_1933(self) -> None:
        # Each id is checked on its own: in CI only the mod's own state files exist, and a missing DH base
        # file must not skip the ids that can be checked.
        found = 0
        for sid in sorted(DEN_HOME_STATES | {FAROES}):
            with self.subTest(state=sid):
                path = next((f for d in STATE_DIRS if d.is_dir() for f in d.glob(f"{sid}-*.txt")), None)
                if path is None:
                    continue
                found += 1
                text = _read(path)
                self.assertRegex(text, rf"\bid\s*=\s*{sid}\b", path)
                history = _blocks(text, "history")
                self.assertTrue(history, f"{path} has no history block")
                ho, hc = history[0]
                dated = re.search(r"\d{4}\.\d+\.\d+\s*=\s*{", text[ho:hc])
                base = text[ho:ho + dated.start()] if dated else text[ho:hc]
                self.assertRegex(base, r"\bowner\s*=\s*DEN\b", f"{path}: state {sid} must start owned by Denmark")
        self.assertGreater(found, 0, f"no Danish state history file found in {STATE_DIRS}")


if __name__ == "__main__":
    unittest.main()
