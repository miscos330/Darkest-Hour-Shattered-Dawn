"""v6.3.0: advisors of the generals who leave SPA in July 1936 must only be activated where they are.

A 1933 observe run (no historical focus, so the Republican AI is free to pick any focus) logged on
1936-10-30
    Cannot find advisor with idea token SPA_Emilio_Mola_Deputy for country in scope SPA
SPA_Civil_War_Outbreak.1 (events/SPA_events.txt) moves Franco, Mola, Sanjurjo, Cabanellas, Orgaz,
Millan Astray and Moscardo to the Nationalist country with set_nationality = SPN. The Republic that
stays behind as SPA could still take DHGE_SPA_july_18_national_rising after it had armed the
unions, which cleared its Republican flag and opened DHGE_SPA_burgos_national_defense_junta, whose
reward activated Mola's Deputy_Leader advisor in a country that no longer had him.

Two rules keep that from coming back:
  * an activate_advisor for any of those generals sits inside an `if` whose limit checks
    has_character for him (and, for a general the civil war events make head of state, that he is
    not the country leader at the time);
  * the two July 1936 focuses exclude each other through the side flags, so the Republic cannot
    stage the rising and the insurgents cannot arm the unions.

Round 2 (adversarial review):
  * the side flags are set only after the split (DHGE_SPA_v13_dec_enter_civil_war_act2 or the
    focuses themselves), and HOI4 pauses rather than cancels a focus whose `available` turns false.
    The wrong side must never be able to START the other side's focus, so the checks also key on
    facts that hold from the split on: the Nationalist country made by create_dynamic_country in
    SPA_Civil_War_Outbreak.1 has cosmetic tag SPN at once, and the same immediate block sets the
    global flag Spanish_Civil_War. Under AI only the cosmetic-SPN country takes the rising at all;
  * Mola died on 3 June 1937, so his advisor activations are also bounded by date < 1937.6.3;
  * the side checks in `available` sit in custom_trigger_tooltip with EN and CN loc, not raw flags.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdx_parser import Node, children_of, parse_file, walk_nodes  # noqa: E402

SCW_EVENT_FILE = MOD / "events" / "SPA_events.txt"
ACT2_DECISION_FILE = MOD / "common" / "decisions" / "DHGE_spa_v13_decisions.txt"
LOC_FILES = {
    "english": MOD / "localisation" / "english" / "DHGE_spa_v13_l_english.yml",
    "simp_chinese": MOD / "localisation" / "simp_chinese" / "DHGE_spa_v13_l_simp_chinese.yml",
}
MOLA_DEATH = (1937, 6, 3)
FOCUS_FILE = MOD / "common" / "national_focus" / "DHGE_spa_focus.txt"
SCAN_DIRS = ("common/national_focus", "common/decisions", "common/scripted_effects", "events", "common/on_actions")


def _scalar(node: Node) -> str | None:
    return node.value if isinstance(node.value, str) else None


def scw_movers() -> set[str]:
    """Characters SPA_Civil_War_Outbreak hands to the Nationalists with set_nationality = SPN."""
    movers: set[str] = set()
    for n in walk_nodes(parse_file(SCW_EVENT_FILE)):
        if n.key != "every_character":
            continue
        body = children_of(n)
        if not any(c.key == "set_nationality" and _scalar(c) == "SPN" for c in body):
            continue
        for c in walk_nodes(body):
            if c.key == "is_character" and _scalar(c):
                movers.add(c.value)
    return movers


def scw_leaders() -> set[str]:
    """Characters the civil-war events make head of state (add_country_leader_role character = X)."""
    leaders: set[str] = set()
    for n in walk_nodes(parse_file(SCW_EVENT_FILE)):
        if n.key == "add_country_leader_role":
            for c in children_of(n):
                if c.key == "character" and _scalar(c):
                    leaders.add(c.value)
    return leaders


def advisor_tokens(characters: set[str]) -> dict[str, str]:
    """idea_token -> character id for the given characters."""
    out: dict[str, str] = {}
    for fp in sorted((MOD / "common" / "characters").glob("*.txt")):
        for top in parse_file(fp):
            if top.key != "characters":
                continue
            for ch in children_of(top):
                if ch.key not in characters:
                    continue
                for role in children_of(ch):
                    if role.key != "advisor":
                        continue
                    for c in children_of(role):
                        if c.key == "idea_token" and _scalar(c):
                            out[c.value] = ch.key
    return out


def _limit_nodes(if_node: Node) -> list[Node]:
    return [n for c in children_of(if_node) if c.key == "limit" for n in walk_nodes(children_of(c))]


def _guards(ancestors: list[Node]) -> tuple[set[str], set[str]]:
    """(characters checked with has_character, characters checked as not country leader) in enclosing ifs."""
    present: set[str] = set()
    not_leader: set[str] = set()
    for a in ancestors:
        if a.key not in ("if", "else_if"):
            continue
        for n in _limit_nodes(a):
            if n.key == "has_character" and _scalar(n):
                present.add(n.value)
            if isinstance(n.value, list):
                for neg in children_of(n):
                    if neg.key == "NOT" and any(
                        c.key == "is_country_leader" and _scalar(c) == "yes" for c in children_of(neg)
                    ):
                        not_leader.add(n.key)
    return present, not_leader


def find_activations(nodes: list[Node], tokens: dict[str, str], ancestors: list[Node], hits: list) -> None:
    for n in nodes:
        if n.key == "activate_advisor" and _scalar(n) in tokens:
            hits.append((n, list(ancestors)))
        if isinstance(n.value, list):
            ancestors.append(n)
            find_activations(n.value, tokens, ancestors, hits)
            ancestors.pop()


def _focus(fid: str) -> Node:
    for n in walk_nodes(parse_file(FOCUS_FILE)):
        if n.key == "focus" and any(c.key == "id" and _scalar(c) == fid for c in children_of(n)):
            return n
    raise AssertionError(f"focus {fid} not found in {FOCUS_FILE.name}")


def _date(text: str) -> tuple[int, ...]:
    parts = [int(x) for x in text.split(".")[:3]]
    return tuple(parts + [1] * (3 - len(parts)))


class _State:
    def __init__(self, *, date: str, cosmetic: str | None = None, global_flags: tuple[str, ...] = (),
                 country_flags: tuple[str, ...] = (), historical: bool = False) -> None:
        self.date = _date(date)
        self.cosmetic = cosmetic
        self.global_flags = set(global_flags)
        self.country_flags = set(country_flags)
        self.historical = historical


def _holds(nodes: list[Node], s: _State) -> bool:
    """AND over a trigger block; models only the trigger keys these focuses use and fails closed on others."""
    return all(_holds_one(n, s) for n in nodes)


def _holds_one(n: Node, s: _State) -> bool:
    k, v = n.key, n.value
    if k == "OR":
        return any(_holds_one(c, s) for c in children_of(n))
    if k == "AND":
        return _holds(children_of(n), s)
    if k == "NOT":  # HOI4 NOT is a NOR over its children
        return not any(_holds_one(c, s) for c in children_of(n))
    if k == "custom_trigger_tooltip":
        return _holds([c for c in children_of(n) if c.key != "tooltip"], s)
    if k == "has_cosmetic_tag":
        return s.cosmetic == v
    if k == "has_global_flag":
        return v in s.global_flags
    if k == "has_country_flag":
        return v in s.country_flags
    if k == "is_historical_focus_on":
        return s.historical == (v == "yes")
    if k == "date" and isinstance(v, str) and n.op in (">", "<"):
        return s.date > _date(v) if n.op == ">" else s.date < _date(v)
    raise AssertionError(f"trigger {k} {n.op} {v!r} (line {n.line}) is not modelled by this test")


def _block(node: Node, key: str) -> list[Node]:
    blocks = [c for c in children_of(node) if c.key == key]
    if len(blocks) != 1:
        raise AssertionError(f"expected one {key} block at line {node.line}, found {len(blocks)}")
    return children_of(blocks[0])


def _available(focus: Node, s: _State) -> bool:
    return _holds(_block(focus, "available"), s)


def _ai_weight(focus: Node, s: _State) -> float:
    weight: float | None = None
    for c in _block(focus, "ai_will_do"):
        if c.key == "factor" and isinstance(c.value, str):
            weight = float(c.value)
        elif c.key == "modifier":
            body = children_of(c)
            factors = [float(m.value) for m in body if m.key == "factor" and isinstance(m.value, str)]
            if len(factors) != 1 or weight is None:
                raise AssertionError(f"modifier at line {c.line}: expected one factor after the base factor")
            if _holds([m for m in body if m.key != "factor"], s):
                weight *= factors[0]
        else:
            raise AssertionError(f"ai_will_do key {c.key} (line {c.line}) is not modelled by this test")
    if weight is None:
        raise AssertionError(f"ai_will_do without factor at line {focus.line}")
    return weight


# Holders of the July 1936 focuses at each stage. SPA_Civil_War_Outbreak.1 sets the global flag and
# creates the Nationalist country with cosmetic tag SPN in one immediate block; side flags come later.
PRE_SPLIT_SPA = _State(date="1936.7.5")
PRE_SPLIT_SPA_HIST = _State(date="1936.7.5", historical=True)
SPLIT_REPUBLIC = _State(date="1936.7.20", global_flags=("Spanish_Civil_War",))
SPLIT_NATIONALIST = _State(date="1936.7.20", cosmetic="SPN", global_flags=("Spanish_Civil_War",))
ACT2_REPUBLIC = _State(date="1936.8.1", global_flags=("Spanish_Civil_War",),
                       country_flags=("DHGE_SPA_act2_rep_active",))
ACT2_NATIONALIST = _State(date="1936.8.1", cosmetic="SPN", global_flags=("Spanish_Civil_War",),
                          country_flags=("DHGE_SPA_act2_nat_active",))


def _loc_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and ":" in s and not s.endswith(":"):
            keys.add(s.split(":", 1)[0])
    return keys


class SpaScwAdvisorGuardTest(unittest.TestCase):
    def test_movers_parsed(self) -> None:
        movers = scw_movers()
        self.assertIn("SPA_Emilio_Mola", movers)
        self.assertIn("SPA_Francisco_Franco", movers)
        self.assertIn("SPA_Emilio_Mola_Deputy", advisor_tokens(movers))

    def test_mover_advisors_activated_only_when_present(self) -> None:
        movers = scw_movers()
        leaders = scw_leaders() & movers
        tokens = advisor_tokens(movers)
        problems: list[str] = []
        for d in SCAN_DIRS:
            for fp in sorted((MOD / d).glob("*.txt")):
                hits: list = []
                find_activations(parse_file(fp), tokens, [], hits)
                for node, ancestors in hits:
                    char = tokens[node.value]
                    present, not_leader = _guards(ancestors)
                    where = f"{fp.relative_to(MOD).as_posix()}:{node.line}"
                    if char not in present:
                        problems.append(f"{where}: activate_advisor = {node.value} without has_character = {char}")
                    if char in leaders and char not in not_leader:
                        problems.append(
                            f"{where}: activate_advisor = {node.value} without {char} = {{ NOT = {{ is_country_leader = yes }} }}"
                        )
        self.assertEqual(problems, [], "\n".join(problems))

    def test_split_facts_the_guards_rely_on(self) -> None:
        """The split marks both sides (global flag, cosmetic SPN) before any side flag exists."""
        event = next(
            n for n in parse_file(SCW_EVENT_FILE)
            if n.key == "country_event"
            and any(c.key == "id" and _scalar(c) == "SPA_Civil_War_Outbreak.1" for c in children_of(n))
        )
        body = list(walk_nodes(_block(event, "immediate")))
        self.assertTrue(any(n.key == "set_global_flag" and _scalar(n) == "Spanish_Civil_War" for n in body))
        dyn = [n for n in body if n.key == "create_dynamic_country"]
        self.assertEqual(len(dyn), 1)
        self.assertTrue(any(c.key == "original_tag" and _scalar(c) == "SPA" for c in children_of(dyn[0])))
        self.assertTrue(any(c.key == "set_cosmetic_tag" and _scalar(c) == "SPN" for c in children_of(dyn[0])))
        self.assertFalse(any(n.key == "set_country_flag" for n in body), "the split itself sets no side flag")
        # The Act II safety decision sets the side flags afterwards, picking the side by the same cosmetic tag.
        decision = next(n for n in parse_file(ACT2_DECISION_FILE)[0].value
                        if n.key == "DHGE_SPA_v13_dec_enter_civil_war_act2")
        branch = next(n for n in walk_nodes(_block(decision, "complete_effect")) if n.key == "if")
        self.assertEqual([(c.key, _scalar(c)) for c in _block(branch, "limit")], [("has_cosmetic_tag", "SPN")])
        self.assertTrue(any(c.key == "set_country_flag" and _scalar(c) == "DHGE_SPA_act2_nat_active"
                            for c in children_of(branch)))

    def test_july_1936_focuses_exclude_each_other(self) -> None:
        rising = _focus("DHGE_SPA_july_18_national_rising")
        unions = _focus("DHGE_SPA_july_18_republic_arms_unions")
        for name, s in (("Act II Republic", ACT2_REPUBLIC), ("Republic right after the split", SPLIT_REPUBLIC)):
            self.assertFalse(_available(rising, s), f"national_rising must be unavailable to the {name}")
            self.assertEqual(_ai_weight(rising, s), 0, f"national_rising AI weight must be 0 for the {name}")
            self.assertTrue(_available(unions, s), f"arms_unions must stay available to the {name}")
            self.assertGreater(_ai_weight(unions, s), 0, f"arms_unions AI weight must be > 0 for the {name}")
        for name, s in (("Act II Nationalists", ACT2_NATIONALIST), ("Nationalists before their side flag", SPLIT_NATIONALIST)):
            self.assertFalse(_available(unions, s), f"arms_unions must be unavailable to the {name}")
            self.assertEqual(_ai_weight(unions, s), 0, f"arms_unions AI weight must be 0 for the {name}")
            self.assertTrue(_available(rising, s), f"national_rising must stay available to the {name}")
            self.assertGreater(_ai_weight(rising, s), 0, f"national_rising AI weight must be > 0 for the {name}")

    def test_pre_split_ai_only_starts_its_own_side(self) -> None:
        """Before the split SPA is the future Republic: its AI never starts the rising; a human still may."""
        rising = _focus("DHGE_SPA_july_18_national_rising")
        unions = _focus("DHGE_SPA_july_18_republic_arms_unions")
        for s in (PRE_SPLIT_SPA, PRE_SPLIT_SPA_HIST):
            self.assertTrue(_available(rising, s), "a human SPA keeps the pre-split rising")
            self.assertEqual(_ai_weight(rising, s), 0, "pre-split SPA AI must not start the rising")
            self.assertTrue(_available(unions, s))
            self.assertGreater(_ai_weight(unions, s), 0)

    def test_mola_advisor_bounded_by_death_date(self) -> None:
        tokens = {"SPA_Emilio_Mola_Deputy": "SPA_Emilio_Mola"}
        seen = 0
        problems: list[str] = []
        for d in SCAN_DIRS:
            for fp in sorted((MOD / d).glob("*.txt")):
                hits: list = []
                find_activations(parse_file(fp), tokens, [], hits)
                for node, ancestors in hits:
                    seen += 1
                    guarded = False
                    for a in ancestors:
                        if a.key not in ("if", "else_if"):
                            continue
                        direct = [n for lim in children_of(a) if lim.key == "limit" for n in children_of(lim)]
                        has_char = any(n.key == "has_character" and _scalar(n) == "SPA_Emilio_Mola" for n in direct)
                        dated = any(n.key == "date" and n.op == "<" and isinstance(n.value, str)
                                    and _date(n.value) <= MOLA_DEATH for n in direct)
                        guarded = guarded or (has_char and dated)
                    if not guarded:
                        problems.append(f"{fp.relative_to(MOD).as_posix()}:{node.line}: activate_advisor = "
                                        "SPA_Emilio_Mola_Deputy without has_character = SPA_Emilio_Mola and "
                                        "date < 1937.6.3 in one limit")
        self.assertGreaterEqual(seen, 2)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_side_checks_have_loc_tooltips(self) -> None:
        loc = {lang: _loc_keys(p) for lang, p in LOC_FILES.items()}
        for fid in ("DHGE_SPA_july_18_national_rising", "DHGE_SPA_july_18_republic_arms_unions"):
            avail = _block(_focus(fid), "available")
            bare = [n.line for top in avail if top.key != "custom_trigger_tooltip"
                    for n in walk_nodes([top]) if n.key in ("has_country_flag", "has_cosmetic_tag")]
            self.assertEqual(bare, [], f"{fid}: side checks outside custom_trigger_tooltip show raw names")
            ctts = [n for n in avail if n.key == "custom_trigger_tooltip"]
            self.assertEqual(len(ctts), 1, fid)
            keys = [_scalar(c) for c in children_of(ctts[0]) if c.key == "tooltip"]
            self.assertEqual(len(keys), 1, fid)
            self.assertTrue(str(keys[0]).startswith("DHGE_v630_spa_"), keys[0])
            for lang, ks in loc.items():
                self.assertIn(keys[0], ks, f"{keys[0]} missing from {lang} loc")


if __name__ == "__main__":
    unittest.main()
