"""Domain base-patch module: puppet_unification (Shattered Dawn v4.1.0 Global Puppet De-Confliction).

Patches 87-91 harmonize legacy base Darkest Hour puppet/occupation decisions & events with the
unified data-driven global puppet engine (`tools/puppet_registry.json`), preventing dynamic tag
collisions (AZH/BMJ/PHJ/ROA/HLS/EGL/PKWN), duplicate decision buttons, and D01..D50 slot exhaustion.

All patches inject `allowed = { always = no }` or non-destructive trigger guards so every existing
verifier marker from Patches 1..86 remains intact, and every patch is strictly idempotent under
both full builds and `--preserve-base` incremental builds.
"""

from __future__ import annotations

import re
from pathlib import Path

from ._common import _check_braces_balanced, _patch_named_block, _read_text_meta, _write_text_meta

# Patches 87-91 and 96 retired in v4.6.0-s1 (decisions/ & events/ promoted to mod/).
_P93_MARKER = "# [v4.2.0 Patch 93] wire Art-Batch B portrait for KOR_Song_Jin_woo"
_P93_SMALL_MARKER = "# [v4.3.0 Patch 93b] wire Art-Batch D-1 small card for KOR_Song_Jin_woo"
_P94_MARKER = "# [v4.2.0 Patch 94] recruit Art-Batch B historical characters"
_P95_MARKER = "# [v4.3.0 Patch 95] wire Art-Batch D-1 cabinet small portraits"
_P97_MARKER = "# [v4.4.0 Patch 97] wire Art-Batch C-1 civilian large portrait for GER_Hjalmar_Schacht"
_P98_MARKER = "# [v4.4.0 Patch 98] wire Art-Batch C-2 civilian large portrait for ENG_Ernest_Bevin"
_P99_MARKER = "# [v4.4.0 Patch 99] wire Art-Batch C-3 civilian large portraits for ITA_Dino_Grandi & JAP_Ugaki_Kazushige"

_P94_RECRUIT_MAP: dict[str, tuple[str, ...]] = {
    "history/countries/LEB - Lebanon.txt": (
        "DHGE_v420_LEB_Henri_Ponsot",
        "DHGE_v420_LEB_Damien_de_Martel",
        "DHGE_v420_LEB_Charles_Debbas",
    ),
    "history/countries/DJI - Djibouti.txt": (
        "DHGE_v420_DJI_Chapon_Baissac",
    ),
    "history/countries/ALB - Albania.txt": (
        "DHGE_v420_ALB_Rexhep_Mitrovica",
        "DHGE_v420_ALB_Mustafa_Merlika_Kruja",
        "DHGE_v420_ALB_Ibrahim_Bicakciu",
    ),
    "history/countries/BLR - Belarus.txt": (
        "DHGE_v420_BLR_Wilhelm_Kube",
    ),
}


def _patch_v420_kor_song_portrait(out_mod: Path) -> int:
    """Patch 93: Wire Art-Batch B large + D-1 small portrait onto base DH common/characters/KOR.txt (KOR_Song_Jin_woo)."""
    fp = out_mod / "common/characters/KOR.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P93_MARKER in txt and _P93_SMALL_MARKER in txt:
        return 0
    def _rep_song(blk: str) -> str:
        nblk = blk
        if _P93_MARKER not in nblk and "GFX_P_Vacant" in nblk:
            nblk = nblk.replace('large = "GFX_P_Vacant"', f'large = "GFX_portrait_KOR_Song_Jin_woo" {_P93_MARKER}', 1)
        if _P93_SMALL_MARKER not in nblk:
            if re.search(r'\bsmall\s*=\s*"GFX_(?:idea_Generic_Minister|P_Vacant)"', nblk):
                nblk = re.sub(
                    r'small\s*=\s*"GFX_(?:idea_Generic_Minister|P_Vacant)"',
                    f'small = "GFX_idea_Song_Jin_woo" {_P93_SMALL_MARKER}',
                    nblk,
                )
            elif "small =" not in nblk:
                nblk = re.sub(
                    r'(large\s*=\s*"GFX_portrait_KOR_Song_Jin_woo"[^\r\n]*)',
                    rf'\1\n\t\t\t\tsmall = "GFX_idea_Song_Jin_woo" {_P93_SMALL_MARKER}',
                    nblk,
                    count=1,
                )
        return nblk
    nt = _patch_named_block(txt, r"^\tKOR_Song_Jin_woo\s*=\s*\{", _rep_song)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 93] common/characters/KOR.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v420_recruit_batch_b_chars(out_mod: Path) -> int:
    """Patch 94: Recruit Art-Batch B historical characters in history/countries/*.txt."""
    patched = 0
    for rel, cids in _P94_RECRUIT_MAP.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P94_MARKER in txt:
            continue
        missing = [cid for cid in cids if not re.search(rf"\brecruit_character\s*=\s*{re.escape(cid)}\b", txt)]
        if not missing:
            continue
        block = nl.join([_P94_MARKER, *[f"recruit_character = {cid}" for cid in missing]])
        nt = txt.rstrip() + nl + nl + block + nl
        assert _check_braces_balanced(nt), f"[Patch 94] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        patched += 1
    return patched


def _patch_v430_batch_d_base_cards(out_mod: Path) -> int:
    """Patch 95: Wire Art-Batch D-1 cabinet small portraits onto base DH common/characters/*.txt."""
    import json as _json

    map_fp = Path(__file__).resolve().parent / "v430_batch_d_base_cards.json"
    if not map_fp.is_file():
        return 0
    card_map: dict[str, list[list[str]]] = _json.loads(map_fp.read_text(encoding="utf-8"))
    patched = 0
    for rel, pairs in card_map.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P95_MARKER in txt:
            continue
        nt = txt
        for cid, new_sp in pairs:
            def _rep_card(blk: str, sp: str = new_sp) -> str:
                if f'small = "{sp}"' in blk:
                    return blk
                if re.search(r'\bsmall\s*=\s*"[^"]+"', blk):
                    return re.sub(r'(\bsmall\s*=\s*)"[^"]+"', rf'\1"{sp}"', blk)
                return re.sub(r'(\blarge\s*=\s*"[^"]+")', rf'\1{nl}\t\t\t\tsmall = "{sp}"', blk, count=1)
            nt = _patch_named_block(nt, rf"^\t{re.escape(cid)}\s*=\s*\{{", _rep_card)
        nt = nt.rstrip() + nl + nl + _P95_MARKER + nl
        assert _check_braces_balanced(nt), f"[Patch 95] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        patched += 1
    return patched


def _patch_v440_ger_schacht_large_portrait(out_mod: Path) -> int:
    """Patch 97: Add Art-Batch C-1 civilian large portrait to base GER_Hjalmar_Schacht without touching army.small."""
    fp = out_mod / "common/characters/GER.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P97_MARKER in txt:
        return 0

    def _rep_schacht(blk: str) -> str:
        if "civilian =" in blk or "GFX_portrait_GER_Hjalmar_Schacht" in blk:
            return blk
        m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
        assert m_p, "[Patch 97] Expected portraits = { block inside GER_Hjalmar_Schacht"
        ins = (
            f"\t\t\tcivilian = {{ {_P97_MARKER}\n"
            '\t\t\t\tlarge = "GFX_portrait_GER_Hjalmar_Schacht"\n'
            "\t\t\t}\n"
        )
        return blk[: m_p.end()] + ins + blk[m_p.end() :]

    nt = _patch_named_block(txt, r"^\tGER_Hjalmar_Schacht\s*=\s*\{", _rep_schacht)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 97] common/characters/GER.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v440_eng_bevin_large_portrait(out_mod: Path) -> int:
    """Patch 98: Add Art-Batch C-2 civilian large portrait to base ENG_Ernest_Bevin without touching army.small."""
    fp = out_mod / "common/characters/ENG.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P98_MARKER in txt:
        return 0

    def _rep_bevin(blk: str) -> str:
        if "civilian =" in blk or "GFX_portrait_ENG_Ernest_Bevin" in blk:
            return blk
        m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
        assert m_p, "[Patch 98] Expected portraits = { block inside ENG_Ernest_Bevin"
        ins = (
            f"\t\t\tcivilian = {{ {_P98_MARKER}\n"
            '\t\t\t\tlarge = "GFX_portrait_ENG_Ernest_Bevin"\n'
            "\t\t\t}\n"
        )
        return blk[: m_p.end()] + ins + blk[m_p.end() :]

    nt = _patch_named_block(txt, r"^\tENG_Ernest_Bevin\s*=\s*\{", _rep_bevin)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 98] common/characters/ENG.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v440_c3_ita_jap_large_portraits(out_mod: Path) -> int:
    """Patch 99: Add Art-Batch C-3 civilian large portraits to base ITA_Dino_Grandi & JAP_Ugaki_Kazushige without touching army.small."""
    changed = 0
    targets = (
        ("common/characters/ITA.txt", r"^\tITA_Dino_Grandi\s*=\s*\{", "GFX_portrait_ITA_Dino_Grandi"),
        ("common/characters/JAP.txt", r"^\tJAP_Ugaki_Kazushige\s*=\s*\{", "GFX_portrait_JAP_Ugaki_Kazushige"),
    )
    for rel, hdr_re, sprite in targets:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P99_MARKER in txt:
            continue

        def _rep(blk: str, _spr: str = sprite, _rel: str = rel) -> str:
            if "civilian =" in blk or _spr in blk:
                return blk
            m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
            assert m_p, f"[Patch 99] Expected portraits = {{ block inside {_rel}"
            ins = (
                f"\t\t\tcivilian = {{ {_P99_MARKER}\n"
                f'\t\t\t\tlarge = "{_spr}"\n'
                "\t\t\t}\n"
            )
            return blk[: m_p.end()] + ins + blk[m_p.end() :]

        nt = _patch_named_block(txt, hdr_re, _rep)
        if nt == txt:
            continue
        assert _check_braces_balanced(nt), f"[Patch 99] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        changed += 1
    return changed


def apply_puppet_unification_patches(out_mod: Path) -> int:
    total = 0
    total += _patch_v420_kor_song_portrait(out_mod)
    total += _patch_v420_recruit_batch_b_chars(out_mod)
    total += _patch_v430_batch_d_base_cards(out_mod)
    total += _patch_v440_ger_schacht_large_portrait(out_mod)
    total += _patch_v440_eng_bevin_large_portrait(out_mod)
    total += _patch_v440_c3_ita_jap_large_portraits(out_mod)
    return total


def verify_puppet_unification_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    kor_fp = out_mod / "common/characters/KOR.txt"
    if kor_fp.is_file():
        ktxt = _read_text_meta(kor_fp)[0]
        if _P93_MARKER not in ktxt or _P93_SMALL_MARKER not in ktxt:
            errs.append("[Patch 93] common/characters/KOR.txt missing KOR_Song_Jin_woo large/small portrait")
    for rel, cids in _P94_RECRUIT_MAP.items():
        fp = out_mod / rel
        if fp.is_file():
            ftxt = _read_text_meta(fp)[0]
            if _P94_MARKER not in ftxt:
                errs.append(f"[Patch 94] {rel} missing Art-Batch B recruit marker")
            for cid in cids:
                if not re.search(rf"\brecruit_character\s*=\s*{re.escape(cid)}\b", ftxt):
                    errs.append(f"[Patch 94] {rel} missing recruit_character = {cid}")
    import json as _json
    map_fp = Path(__file__).resolve().parent / "v430_batch_d_base_cards.json"
    if map_fp.is_file():
        for rel in _json.loads(map_fp.read_text(encoding="utf-8")):
            fp = out_mod / rel
            if fp.is_file() and _P95_MARKER not in _read_text_meta(fp)[0]:
                errs.append(f"[Patch 95] {rel} missing Art-Batch D-1 base card marker")
    ger_chr = out_mod / "common/characters/GER.txt"
    if ger_chr.is_file() and _P97_MARKER not in _read_text_meta(ger_chr)[0]:
        errs.append("[Patch 97] common/characters/GER.txt missing GER_Hjalmar_Schacht civilian large portrait")
    eng_chr = out_mod / "common/characters/ENG.txt"
    if eng_chr.is_file() and _P98_MARKER not in _read_text_meta(eng_chr)[0]:
        errs.append("[Patch 98] common/characters/ENG.txt missing ENG_Ernest_Bevin civilian large portrait")
    for rel, cname in (
        ("common/characters/ITA.txt", "ITA_Dino_Grandi"),
        ("common/characters/JAP.txt", "JAP_Ugaki_Kazushige"),
    ):
        c_chr = out_mod / rel
        if c_chr.is_file() and _P99_MARKER not in _read_text_meta(c_chr)[0]:
            errs.append(f"[Patch 99] {rel} missing {cname} civilian large portrait")
    return errs


__all__ = [
    "apply_puppet_unification_patches",
    "verify_puppet_unification_patches",
]
