"""Dual-portrait coverage for every head-of-state and Deputy_Leader capable character (v6.5.0).

The second political portrait resolves "GFX_P_<character_token>_0" (GetCharacterPortraitP in
_Characters_Portraits_scripted_localisation.txt). A character is blank there when it has no
character_token variable or no GFX_P_<id>_0 sprite. This tool closes both gaps:

  1. mod/interface/DHGE_v650_dual_portrait_fallback.gfx: a GFX_P_<id>_0 sprite for every capable
     character without one, pointing at a texture that exists (the character's own large portrait,
     else the country's vacant arms, else the generic vacant portrait).
  2. mod/common/scripted_effects/DHGE_v650_dual_portrait_token_effects.txt: a country-scope refresh
     that gives the head of state and the incumbent deputy their token, run from on_actions for
     characters recruited or promoted after startup. Every id is tested with has_character before
     is_character runs, because is_character logs an error for each character the game never recruited.
     mod/common/synchronized_dynamic_tokens/DHGE_v650_portrait_tokens.txt registers the tokens that no
     other synchronized token file lists.
  3. common/characters/*.txt: every Deputy_Leader on_add sets its own character_token next to
     is_incumbent_deputy, so a deputy appointed at any time carries its token.

The startup initializer (DHGE_v550_char_tokens_effects.txt, tools/unroll_v550_meta.py) picks up the
fallback sprites automatically because it intersects history recruits with mod/interface GFX_P sprites.

Usage: python -X utf8 tools/build_v650_dual_portraits.py [--check]
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import pdx_parser as P  # noqa: E402
from _paths import resolve_hoi4_game_dir  # noqa: E402

ROOT = TOOLS_DIR.parent
MOD = ROOT / "mod"
PKG = ROOT / "release_standalone" / "ShatteredDawn"
VANILLA = resolve_hoi4_game_dir()

FALLBACK_GFX_REL = "interface/DHGE_v650_dual_portrait_fallback.gfx"
TOKEN_EFFECTS_REL = "common/scripted_effects/DHGE_v650_dual_portrait_token_effects.txt"
TOKEN_LIST_REL = "common/synchronized_dynamic_tokens/DHGE_v650_portrait_tokens.txt"
GENERIC_VACANT_SPRITE = "GFX_P_Vacant"

# Same person, portrait registered under a different id
ALIASES = {
    "USA_Allan_L_Benson": "GFX_P_USA_Allan_Benson_0",
    # He rules from September 1938; portrait _0 wears a Knight's Cross, which did not exist yet.
    "GER_Erwin_von_Witzleben": "GFX_M_GER_Erwin_von_Witzleben_1",
}

FLAG_LINE = "set_character_flag = is_incumbent_deputy"


@dataclass
class Character:
    cid: str
    rel: str
    line: int
    leader: bool = False
    deputy: bool = False
    large: list[str] = field(default_factory=list)  # civilian, army, navy order


def overlay(rel_dir: str, pattern: str) -> dict[str, Path]:
    """Package files overridden by mod/ files at the same relative path."""
    out: dict[str, Path] = {}
    for base in (PKG, MOD):
        d = base / rel_dir
        if d.is_dir():
            for f in d.rglob(pattern):
                out[f.relative_to(base).as_posix()] = f
    return out


def load_characters() -> dict[str, Character]:
    chars: dict[str, Character] = {}
    for rel, fp in sorted(overlay("common/characters", "*.txt").items()):
        for top in P.parse_file(fp):
            if top.key != "characters":
                continue
            for node in P.children_of(top):
                if not isinstance(node.value, list) or node.key is None:
                    continue
                kids = node.value
                ch = Character(node.key, rel, node.line)
                ch.leader = any(k.key == "country_leader" for k in kids)
                ch.deputy = any(
                    P.first_scalar(P.children_of(a), "slot") == "Deputy_Leader" for a in P.get_nodes(kids, "advisor")
                )
                for portraits in P.get_nodes(kids, "portraits"):
                    for kind in ("civilian", "army", "navy"):
                        for k in P.get_nodes(P.children_of(portraits), kind):
                            large = P.first_scalar(P.children_of(k), "large")
                            if large:
                                ch.large.append(large)
                chars[ch.cid] = ch
    return chars


def dynamic_role_characters(chars: dict[str, Character]) -> set[str]:
    """Characters that gain a head-of-state or Deputy_Leader role from add_*_role in script."""
    found: set[str] = set()
    for sub in ("common", "events", "history"):
        for fp in sorted((MOD / sub).rglob("*.txt")):
            text, _ = P.read_text_lossless(fp)
            if "add_country_leader_role" not in text and "add_advisor_role" not in text:
                continue

            def visit(nodes: list[P.Node], parent_key: str | None) -> None:
                for n in nodes:
                    if not isinstance(n.value, list):
                        continue
                    if n.key in ("add_country_leader_role", "add_advisor_role"):
                        kids = n.value
                        grants_role = n.key == "add_country_leader_role" or any(
                            P.first_scalar(P.children_of(a), "slot") == "Deputy_Leader" for a in P.get_nodes(kids, "advisor")
                        )
                        target = P.first_scalar(kids, "character") or parent_key
                        if grants_role and target in chars:
                            found.add(target)
                    visit(n.value, n.key)

            visit(P.parse_text(text), None)
    return found


def capable_characters() -> tuple[dict[str, Character], list[str]]:
    chars = load_characters()
    capable = {c for c, ch in chars.items() if ch.leader or ch.deputy} | dynamic_role_characters(chars)
    return chars, sorted(capable)


def sprite_index() -> dict[str, tuple[str, str | None]]:
    """name -> (gfx rel path, texturefile) across vanilla, package and mod; the fallback file is excluded."""
    files: dict[str, Path] = {}
    for base in (VANILLA, PKG, MOD):
        d = base / "interface"
        if d.is_dir():
            for f in d.rglob("*.gfx"):
                files[f.relative_to(base).as_posix()] = f
    files.pop(FALLBACK_GFX_REL, None)
    sprites: dict[str, tuple[str, str | None]] = {}
    for rel, fp in sorted(files.items()):
        text = fp.read_text(encoding="utf-8-sig", errors="ignore")
        text = re.sub(r"#[^\n]*", "", text)
        for m in re.finditer(r"spriteType\s*=\s*\{(.*?)\}", text, re.S | re.I):
            body = m.group(1)
            name = re.search(r'\bname\s*=\s*"?([^"\s}]+)"?', body)
            tex = re.search(r'\btexturefile\s*=\s*"?([^"\s}]+)"?', body, re.I)
            if name:
                sprites[name.group(1)] = (rel, tex.group(1).replace("\\", "/") if tex else None)
    return sprites


def texture_exists(path: str | None) -> bool:
    return bool(path) and any((base / path).is_file() for base in (MOD, PKG, VANILLA))


def country_tag(cid: str) -> str | None:
    m = re.match(r"^(?:DHGE_(?:v\d+_|act2_)?)?([A-Z][A-Z0-9]{2})_", cid)
    return m.group(1) if m else None


def resolve_texture(ch: Character, sprites: dict[str, tuple[str, str | None]], lower: dict[str, str]) -> tuple[str, str]:
    """Return (texture path, reason) for a capable character that has no GFX_P_<id>_0 sprite."""

    def sprite_texture(name: str) -> str | None:
        real = name if name in sprites else lower.get(name.lower())
        if real is None:
            return None
        tex = sprites[real][1]
        return tex if texture_exists(tex) else None

    if ch.cid in ALIASES:
        tex = sprite_texture(ALIASES[ch.cid])
        if tex:
            return tex, f"alias {ALIASES[ch.cid]}"
    for large in ch.large:
        tex = sprite_texture(large) if large.startswith("GFX_") else (large if texture_exists(large) else None)
        if tex:
            return tex, f"own portrait {large}"
    tag = country_tag(ch.cid)
    if tag:
        tex = sprite_texture(f"GFX_P_{tag}_Vacant_0")
        if tex:
            return tex, f"vacant arms GFX_P_{tag}_Vacant_0"
    tex = sprite_texture(GENERIC_VACANT_SPRITE)
    if not tex:
        raise SystemExit(f"[build_v650_dual_portraits] {GENERIC_VACANT_SPRITE} has no texture; cannot build fallbacks")
    return tex, f"generic {GENERIC_VACANT_SPRITE}"


def fallback_plan() -> tuple[dict[str, Character], list[str], dict[str, tuple[str, str]]]:
    chars, capable = capable_characters()
    sprites = sprite_index()
    lower = {k.lower(): k for k in sprites}
    plan: dict[str, tuple[str, str]] = {}
    for cid in capable:
        own = sprites.get(f"GFX_P_{cid}_0")
        if own and texture_exists(own[1]):
            continue
        plan[cid] = resolve_texture(chars[cid], sprites, lower)
    return chars, capable, plan


def build_fallback_gfx_text(plan: dict[str, tuple[str, str]]) -> str:
    lines = [
        "# Darkest Hour: Shattered Dawn (v6.5.0) - generated by tools/build_v650_dual_portraits.py; do not edit by hand",
        "# GetCharacterPortraitP resolves GFX_P_<character id>_0 for the second political portrait. These heads of state",
        "# and deputies had no such sprite, so each points at its own large portrait, else its country's vacant arms.",
        "spriteTypes = {",
    ]
    for cid, (tex, reason) in sorted(plan.items()):
        lines += [
            f"\t# {reason}",
            "\tspriteType = {",
            f'\t\tname = "GFX_P_{cid}_0"',
            f'\t\ttexturefile = "{tex}"',
            "\t}",
        ]
    lines.append("}")
    return "\n".join(lines) + "\n"


def known_tags() -> set[str]:
    tags: set[str] = set()
    for base in (VANILLA, PKG, MOD):
        d = base / "common" / "country_tags"
        if d.is_dir():
            for f in d.glob("*.txt"):
                text = re.sub(r"#[^\n]*", "", f.read_text(encoding="utf-8-sig", errors="ignore"))
                tags.update(re.findall(r"^\s*([A-Z][A-Z0-9]{2})\s*=", text, re.M))
    return tags


def home_tag(ch: Character, tags: set[str]) -> str | None:
    """The tag a character is defined for: its id prefix, else the tag-named file it lives in; None when unclear."""
    tag = country_tag(ch.cid)
    if tag in tags:
        return tag
    stem = Path(ch.rel).stem
    return stem if stem in tags else None


def group_by_home_tag(chars: dict[str, Character], capable: list[str]) -> dict[str, list[str]]:
    tags = known_tags()
    groups: dict[str, list[str]] = {}
    for cid in capable:
        tag = home_tag(chars[cid], tags)
        if tag:
            groups.setdefault(tag, []).append(cid)
    return {t: sorted(ids) for t, ids in sorted(groups.items())}


NEEDS_TOKEN = "NOT = { has_variable = character_token } OR = { is_country_leader = yes has_character_flag = is_incumbent_deputy }"
NO_TOKEN_FLAG = "DHGE_v650_no_portrait_token"
STILL_NEEDS_TOKEN = f"any_character = {{ {NEEDS_TOKEN} NOT = {{ has_character_flag = {NO_TOKEN_FLAG} }} }}"


def guarded_token_line(cid: str, indent: str) -> str:
    return (
        f"{indent}if = {{ limit = {{ has_character = {cid} }} every_character = {{ limit = {{ is_character = {cid} "
        f"{NEEDS_TOKEN} }} set_variable = {{ character_token = token:{cid} }} }} }}"
    )


def build_token_effects_text(capable: list[str], groups: dict[str, list[str]]) -> str:
    lines = [
        "# Darkest Hour: Shattered Dawn (v6.5.0) - generated by tools/build_v650_dual_portraits.py; do not edit by hand",
        "# character_token feeds GetCharacterPortraitP (GFX_P_<token>_0). Deputy_Leader on_add blocks set it directly;",
        "# this map covers heads of state recruited or promoted after the startup initializer ran.",
        "#",
        "# is_character logs an error for every id the game has not recruited, so each id is first tested with the",
        "# country-scope has_character, which is silent for unrecruited characters. Ids of the country's own tag run",
        "# first; the full list only runs while a leader or deputy still lacks a token (characters recruited by",
        "# another tag, or ids with no clear home tag). A leader or deputy with no entry at all is flagged once so",
        "# later government changes skip the full list for it.",
        "",
        "# Country scope: only the current head of state and the incumbent deputy, and only once per character",
        "DHGE_v650_refresh_character_tokens_effect = {",
        "\tif = {",
        f"\t\tlimit = {{ {STILL_NEEDS_TOKEN} }}",
    ]
    for i, (tag, ids) in enumerate(groups.items()):
        kw = "if" if i == 0 else "else_if"
        lines.append(f"\t\t{kw} = {{")
        lines.append(f"\t\t\tlimit = {{ original_tag = {tag} }}")
        lines += [guarded_token_line(cid, "\t\t\t") for cid in ids]
        lines.append("\t\t}")
    lines += [
        "\t\tif = {",
        f"\t\t\tlimit = {{ {STILL_NEEDS_TOKEN} }}",
    ]
    lines += [guarded_token_line(cid, "\t\t\t") for cid in capable]
    lines += [
        f"\t\t\tevery_character = {{ limit = {{ {NEEDS_TOKEN} }} set_character_flag = {NO_TOKEN_FLAG} }}",
        "\t\t}",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def registered_elsewhere() -> set[str]:
    """Tokens already listed in the other synchronized_dynamic_tokens files (package overlaid by mod)."""
    found: set[str] = set()
    for rel, fp in overlay("common/synchronized_dynamic_tokens", "*.txt").items():
        if rel == TOKEN_LIST_REL:
            continue
        text = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
        found.update(text.split())
    return found


def build_token_list_text(capable: list[str], elsewhere: set[str]) -> str:
    """Bare token list, the format the engine reads; ids registered in another file are left out."""
    return "".join(f"{cid}\n" for cid in capable if cid not in elsewhere)


def patch_deputy_on_add(text: str) -> tuple[str, int]:
    """Insert `set_variable = { character_token = token:<id> }` after the is_incumbent_deputy flag in every
    Deputy_Leader on_add. Idempotent; keeps the file's newline style."""
    nl = "\r\n" if "\r\n" in text else "\n"
    inserts: list[tuple[int, str]] = []
    for top in P.parse_text(text):
        if top.key != "characters":
            continue
        for node in P.children_of(top):
            for adv in P.get_nodes(P.children_of(node), "advisor"):
                kids = P.children_of(adv)
                if P.first_scalar(kids, "slot") != "Deputy_Leader":
                    continue
                for on_add in P.get_nodes(kids, "on_add"):
                    body = text[on_add.start:on_add.end]
                    want = f"set_variable = {{ character_token = token:{node.key} }}"
                    if want in body:
                        continue
                    idx = body.find(FLAG_LINE)
                    if idx < 0:
                        continue
                    abs_idx = on_add.start + idx
                    line_start = text.rfind("\n", 0, abs_idx) + 1
                    indent = text[line_start:abs_idx]
                    line_end = text.find("\n", abs_idx)
                    insert_at = line_end + 1
                    inserts.append((insert_at, f"{indent}{want}{nl}"))
    for pos, s in sorted(inserts, reverse=True):
        text = text[:pos] + s + text[pos:]
    return text, len(inserts)


def write_exact(fp: Path, text: str, bom: bool) -> None:
    data = text.encode("utf-8")
    fp.write_bytes((b"\xef\xbb\xbf" if bom else b"") + data)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    chars, capable, plan = fallback_plan()
    groups = group_by_home_tag(chars, capable)
    token_list = build_token_list_text(capable, registered_elsewhere())
    outputs = {
        MOD / FALLBACK_GFX_REL: build_fallback_gfx_text(plan),
        MOD / TOKEN_EFFECTS_REL: build_token_effects_text(capable, groups),
        MOD / TOKEN_LIST_REL: token_list,
    }
    stale = []
    for fp, text in outputs.items():
        cur = fp.read_bytes().decode("utf-8") if fp.is_file() else None
        if cur != text:
            stale.append(fp.relative_to(ROOT).as_posix())
            if not check:
                write_exact(fp, text, bom=False)
    patched = 0
    for fp in sorted((MOD / "common/characters").glob("*.txt")):
        raw = fp.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
        new, n = patch_deputy_on_add(text)
        if n:
            patched += n
            stale.append(fp.relative_to(ROOT).as_posix())
            if not check:
                write_exact(fp, new, bom)
    grouped = sum(len(ids) for ids in groups.values())
    print(
        f"[build_v650_dual_portraits] capable={len(capable)} grouped={grouped} tags={len(groups)} "
        f"synced_tokens={len(token_list.split())} fallback_sprites={len(plan)} on_add_inserts={patched}"
    )
    if check and stale:
        for rel in stale:
            print(f"  STALE: {rel}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
