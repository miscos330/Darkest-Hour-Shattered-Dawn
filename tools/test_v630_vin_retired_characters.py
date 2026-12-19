"""v6.3.0: script must not update a character after the event that kills or retires him.

A 1933 run logged, on 1941-02-07,
    DHGE_vin_focus.txt:966: set_portraits: Character VIN_Pierre_Pasquier has been retired.
    DHGE_vin_focus.txt:967: add_advisor_role: Character VIN_Pierre_Pasquier has been retired.
and the Spanish tree activated Emilio Mola's deputy idea with no check that he was still alive.

DEATHS lists characters whose removal is tied to a dated event. Each entry is checked against the
event file, so the table cannot drift from the script that does the removing:
  * Pierre Pasquier, Governor-General of Indochina, died in the Emeraude crash on 15 January 1934.
    FRA_Colonies.12 (date > 1934.1.15) kills him with kill_country_leader, but only while VIN is a
    French subject with him as ruling leader.
  * Emilio Mola died when his plane crashed near Alcocero on 3 June 1937.
    SPN_Civil_War_Politics.1 (date > 1937.6.3) retires him with retire_character.

Every effect that updates one of them (a `character = X` field as in set_portraits / add_advisor_role /
add_country_leader_role / promote_character, the short promote_character / retire_character forms,
activate_advisor or add_ideas of one of his idea tokens, or an `X = { ... }` character scope used as an
effect) must sit inside an if / else_if whose own limit has, at its top level, either `date < D` with D
on or before his death, or `has_character = X`. Triggers, the removing event itself and the sites in
CHAIN_BOUNDED (each with the reason it cannot run after the death) are left out.

Run: python -X utf8 -m unittest tools/test_v630_vin_retired_characters.py -v
"""
from __future__ import annotations

import re
import sys
import unittest
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
SCAN_DIRS = (
    "common/national_focus",
    "common/decisions",
    "common/scripted_effects",
    "common/on_actions",
    "events",
)
CHARACTER_DIR = MOD / "common" / "characters"


@dataclass(frozen=True)
class Death:
    event_file: str
    event_id: str
    effect: str  # the effect in that event that removes him
    date: tuple[int, int, int]  # the event fires only after this date


DEATHS = {
    "VIN_Pierre_Pasquier": Death("events/FRA_events.txt", "FRA_Colonies.12", "kill_country_leader", (1934, 1, 15)),
    "SPA_Emilio_Mola": Death("events/SPA_events.txt", "SPN_Civil_War_Politics.1", "retire_character", (1937, 6, 3)),
}
RETIRING_EFFECTS = {"kill_country_leader", "retire_character"}

# (file, event id, character) -> why the unguarded site cannot run after the death.
CHAIN_BOUNDED = {
    ("events/SPA_events.txt", "SPN_Civil_War_Politics.3", "SPA_Emilio_Mola"): (
        "is_triggered_only; fired 1 day after SPA_Civil_War_Outbreak.2, the end of the chain that starts at "
        "SPA_PreWar.6 (trigger date < 1937.1.1) and adds 121 days of fixed delays, so it lands by about "
        "1937-05-01, a month before SPN_Civil_War_Politics.1 can retire Mola"
    ),
}

EVENT_BLOCKS = {"country_event", "news_event", "state_event", "unit_leader_event", "operative_leader_event"}
TRIGGER_BLOCKS = {
    "limit", "trigger", "available", "allowed", "visible", "bypass", "allow_branch", "potential",
    "cancel_trigger", "remove_trigger", "target_trigger", "target_root_trigger", "cancel", "is_valid",
    "ai_will_do", "ai_chance", "mean_time_to_happen", "modifier", "custom_trigger_tooltip",
    "has_country_leader",
}
GUARD_BLOCKS = {"if", "else_if"}
COMMENT_RE = re.compile(r"#[^\n]*")
BLOCK_NAME_RE = re.compile(r"([A-Za-z0-9_.@:]+)\s*=\s*$")
DATE_LT_RE = re.compile(r"\bdate\s*<\s*(\d{3,4})\.(\d{1,2})\.(\d{1,2})")
LIMIT_RE = re.compile(r"limit\s*=\s*{")


def _read(p: Path) -> str:
    # Stripping comments to end of line keeps every newline, so offsets map to the same line numbers.
    return COMMENT_RE.sub("", p.read_text(encoding="utf-8-sig", errors="replace"))


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _match_close(text: str, open_idx: int) -> int:
    depth = 0
    for j in range(open_idx, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return len(text)


def _enclosing_blocks(text: str, pos: int) -> list[tuple[str, int, int]]:
    """(name, open_brace_index, close_brace_index) of every block around pos, innermost first."""
    out: list[tuple[str, int, int]] = []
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
            m = BLOCK_NAME_RE.search(text, max(0, i - 120), i)
            out.append((m.group(1) if m else "", i, _match_close(text, i)))
    return out


def _limit_of(text: str, open_idx: int, close_idx: int) -> str:
    """The `limit = { ... }` that belongs to the block itself, not one nested deeper."""
    depth = 0
    for j in range(open_idx + 1, close_idx):
        ch = text[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0 and ch == "l" and not (text[j - 1].isalnum() or text[j - 1] == "_"):
            m = LIMIT_RE.match(text, j)
            if m:
                start = m.end() - 1
                return text[start:_match_close(text, start) + 1]
    return ""


def _top_level(limit: str, pos: int) -> bool:
    """True if only `limit = {` encloses pos, i.e. it is not under an OR / NOT / nested scope."""
    return len(_enclosing_blocks(limit, pos)) == 1


def guard_kind(limit: str, name: str, death: tuple[int, int, int]) -> str | None:
    for m in DATE_LT_RE.finditer(limit):
        if tuple(map(int, m.groups())) <= death and _top_level(limit, m.start()):
            return "date_guard"
    for m in re.finditer(r"\bhas_character\s*=\s*" + re.escape(name) + r"\b", limit):
        if _top_level(limit, m.start()):
            return "has_character_guard"
    return None


def update_sites(text: str, name: str, tokens: set[str]) -> dict[int, str]:
    """Offset -> rule for every reference that would update the character if run as an effect."""
    n = re.escape(name)
    rules = [
        ("character_field", rf"\bcharacter\s*=\s*{n}\b"),
        ("short_form", rf"\b(?:promote_character|retire_character)\s*=\s*{n}\b"),
        ("scope_block", rf"(?<![\w:.@]){n}\s*=\s*{{"),
    ]
    for tok in sorted(tokens):
        t = re.escape(tok)
        rules.append(("idea_token", rf"\b(?:activate_advisor|add_ideas)\s*=\s*{t}\b"))
        rules.append(("idea_token", rf"\badd_ideas\s*=\s*{{[^{{}}]*?(?<![\w.]){t}\b"))
    sites: dict[int, str] = {}
    for rule, pat in rules:
        for m in re.finditer(pat, text):
            sites.setdefault(m.start(), rule)
    return sites


def _event_id(text: str, block: tuple[str, int, int] | None) -> str:
    if block is None:
        return ""
    # The event's own id comes before any `country_event = { id = ... }` it fires from its options.
    m = re.search(r"\bid\s*=\s*([\w.]+)", text[block[1]:block[2]])
    return m.group(1) if m else ""


def classify(text: str, rel: str, name: str, death: Death, tokens: set[str]) -> list[tuple[int, str, str, str]]:
    """(line, rule, outcome, event id) per site; outcome is skip_*, a guard kind, chain_bounded or VIOLATION."""
    out: list[tuple[int, str, str, str]] = []
    for pos, rule in sorted(update_sites(text, name, tokens).items()):
        blocks = _enclosing_blocks(text, pos)
        event_id = _event_id(text, next((b for b in blocks if b[0] in EVENT_BLOCKS), None))
        if rel == death.event_file and event_id == death.event_id:
            outcome = "skip_removing_event"
        elif any(b[0] in TRIGGER_BLOCKS for b in blocks):
            outcome = "skip_trigger"
        else:
            guards = (guard_kind(_limit_of(text, b[1], b[2]), name, death.date) for b in blocks if b[0] in GUARD_BLOCKS)
            fallback = "chain_bounded" if (rel, event_id, name) in CHAIN_BOUNDED else "VIOLATION"
            outcome = next((g for g in guards if g), fallback)
            # has_character alone is not proven to turn false once a character is retired (the logged error
            # says the retired character still exists), so it only counts for the scripted token effects,
            # which just set variables. Focuses, events and decisions need the date guard.
            if outcome == "has_character_guard" and not rel.startswith("common/scripted_effects/"):
                outcome = "VIOLATION"
        out.append((_line(text, pos), rule, outcome, event_id))
    return out


def _scan_files() -> list[tuple[str, str]]:
    files: list[tuple[str, str]] = []
    for d in SCAN_DIRS:
        for p in sorted((MOD / d).rglob("*.txt")):
            files.append((p.relative_to(MOD).as_posix(), _read(p)))
    return files


def idea_tokens(name: str, files: list[tuple[str, str]]) -> set[str]:
    """Idea tokens of the character: from his definition and from every add_advisor_role naming him."""
    tokens: set[str] = set()
    head = re.compile(rf"(?<![\w:.@]){re.escape(name)}\s*=\s*{{")
    for p in sorted(CHARACTER_DIR.glob("*.txt")):
        text = _read(p)
        for m in head.finditer(text):
            body = text[m.end() - 1:_match_close(text, m.end() - 1)]
            tokens.update(re.findall(r"\bidea_token\s*=\s*([\w.]+)", body))
    role = re.compile(r"\badd_advisor_role\s*=\s*{")
    named = re.compile(rf"\bcharacter\s*=\s*{re.escape(name)}\b")
    for _, text in files:
        if name not in text:
            continue
        for m in role.finditer(text):
            body = text[m.end() - 1:_match_close(text, m.end() - 1)]
            if named.search(body):
                tokens.update(re.findall(r"\bidea_token\s*=\s*([\w.]+)", body))
    return tokens


def scan(files: list[tuple[str, str]]) -> tuple[list[str], Counter, set[tuple[str, str, str]]]:
    """Violations, (outcome, rule) counts and the CHAIN_BOUNDED keys that were needed."""
    problems: list[str] = []
    counts: Counter = Counter()
    used: set[tuple[str, str, str]] = set()
    for name, death in DEATHS.items():
        tokens = idea_tokens(name, files)
        needles = {name, *tokens}
        for rel, text in files:
            if not any(nd in text for nd in needles):
                continue
            for line, rule, outcome, event_id in classify(text, rel, name, death, tokens):
                counts[(outcome, rule)] += 1
                if outcome == "chain_bounded":
                    used.add((rel, event_id, name))
                elif outcome == "VIOLATION":
                    problems.append(
                        f"{rel}:{line} [{rule}] updates {name} without an if/limit "
                        f"date < {'.'.join(map(str, death.date))} or has_character = {name}"
                    )
    return problems, counts, used


class RetiredCharacterTest(unittest.TestCase):
    def test_death_table_matches_events(self) -> None:
        for name, death in DEATHS.items():
            self.assertIn(death.effect, RETIRING_EFFECTS, f"{name}: unknown removal effect {death.effect}")
            text = _read(MOD / death.event_file)
            m = re.search(r"\bid\s*=\s*" + re.escape(death.event_id) + r"\b", text)
            self.assertIsNotNone(m, f"{death.event_id} not found in {death.event_file}")
            ev = next(b for b in _enclosing_blocks(text, m.start()) if b[0] in EVENT_BLOCKS)
            body = text[ev[1]:ev[2]]
            self.assertRegex(body, rf"\b{re.escape(name)}\b", f"{death.event_id} no longer names {name}")
            if death.effect == "retire_character":
                self.assertRegex(body, rf"\bretire_character\s*=\s*{re.escape(name)}\b",
                                 f"{death.event_id} no longer retires {name}")
            else:
                self.assertRegex(body, r"\bkill_country_leader\s*=\s*yes\b", f"{death.event_id} no longer kills {name}")
            y, mo, d = death.date
            self.assertRegex(body, rf"\bdate\s*>\s*{y}\.{mo}\.{d}\b", f"{death.event_id} date gate changed")

    def test_scripts_do_not_update_retired_characters(self) -> None:
        problems, counts, used = scan(_scan_files())
        summary = ", ".join(f"{o}/{r}={c}" for (o, r), c in sorted(counts.items()))
        print(f"\n[retired-characters] {summary}", file=sys.stderr)
        self.assertEqual(problems, [], "\n".join(problems))
        stale = sorted(set(CHAIN_BOUNDED) - used)
        self.assertEqual(stale, [], f"CHAIN_BOUNDED entries no longer needed: {stale}")

    def test_idea_tokens_resolved(self) -> None:
        files = _scan_files()
        self.assertIn("SPA_Emilio_Mola_Deputy", idea_tokens("SPA_Emilio_Mola", files))
        self.assertIn("DHGE_VIN_pasquier_am", idea_tokens("VIN_Pierre_Pasquier", files))

    def test_checker_flags_ungated_use(self) -> None:
        death = Death("events/x.txt", "x.1", "retire_character", (1934, 1, 15))

        def outcomes(src: str) -> list[str]:
            return [o for _, _, o, _ in classify(src, "common/national_focus/t.txt", "X", death, {"X_tok"})]

        self.assertEqual(outcomes("r = { add_advisor_role = { character = X activate = yes } }"), ["VIOLATION"])
        self.assertEqual(
            outcomes("r = { if = { limit = { date < 1934.1.15 } add_advisor_role = { character = X } } }"),
            ["date_guard"],
        )
        # has_character alone is not enough in a focus, event or decision; only the scripted token effects
        # (which just set variables) may rely on it.
        self.assertEqual(
            outcomes("r = { if = { limit = { has_character = X } set_portraits = { character = X } } }"),
            ["VIOLATION"],
        )
        self.assertEqual(
            [o for _, _, o, _ in classify("e = { if = { limit = { has_character = X } X = { set_variable = { v = 1 } } } }",
                                          "common/scripted_effects/t.txt", "X", death, {"X_tok"})],
            ["has_character_guard"],
        )
        # A date after the death is no guard; neither is has_character under OR / NOT.
        self.assertEqual(
            outcomes("r = { if = { limit = { date < 1941.1.1 } set_portraits = { character = X } } }"),
            ["VIOLATION"],
        )
        self.assertEqual(
            outcomes("r = { if = { limit = { OR = { has_character = X tag = VIN } } promote_character = X } }"),
            ["VIOLATION"],
        )
        self.assertEqual(
            outcomes("r = { if = { limit = { NOT = { has_character = X } } X = { set_character_flag = f } } }"),
            ["VIOLATION"],
        )
        # The guard must be the if's own limit, not one of a nested if that does not enclose the effect.
        self.assertEqual(
            outcomes("r = { if = { limit = { tag = VIN } if = { limit = { has_character = X } } "
                     "add_country_leader_role = { character = X } } }"),
            ["VIOLATION"],
        )
        self.assertEqual(outcomes("r = { activate_advisor = X_tok }"), ["VIOLATION"])
        self.assertEqual(outcomes("r = { add_ideas = { foo X_tok } }"), ["VIOLATION"])
        self.assertEqual(outcomes("r = { X = { set_variable = { v = 1 } } }"), ["VIOLATION"])
        self.assertEqual(
            outcomes("r = { if = { limit = { X = { is_country_leader = yes } } set_country_flag = f } }"),
            ["skip_trigger"],
        )
        self.assertEqual(outcomes("available = { has_country_leader = { character = X } }"), ["skip_trigger"])
        self.assertEqual(outcomes("r = { set_variable = { t = token:X } } t = { has_character = X }"), [])

    def test_removing_event_and_chain_bounded_sites(self) -> None:
        death = Death("events/x.txt", "x.1", "retire_character", (1934, 1, 15))
        src = "country_event = { id = x.1 option = { retire_character = X } }"
        self.assertEqual([o for _, _, o, _ in classify(src, "events/x.txt", "X", death, set())],
                         ["skip_removing_event"])
        self.assertEqual([o for _, _, o, _ in classify(src, "events/y.txt", "X", death, set())], ["VIOLATION"])


if __name__ == "__main__":
    unittest.main()
