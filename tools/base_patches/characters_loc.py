"""Domain base-patch module: characters_loc (split from tools/dh_base_patch_specs.py in v3.1.0)."""

from __future__ import annotations

from ._common import (
    re,
    Path,
    UTF8_BOM,
    FALLBACK_MINISTER_SPRITE,
    _read_text_meta,
    _write_text_meta,
    _find_matching_brace,
    _strip_comments,
    _check_braces_balanced,
    _comment_lines_block,
    _inject_small_into_char_block,
    _collect_dynamic_advisor_targets,
    _BARBAROSSA_LAUNCH_AI_V221,
    _BARBAROSSA_LAUNCH_AI_RAW,
    _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT,
    _BARBAROSSA_LAUNCH_AI_V210_BARE,
    _upgrade_barbarossa_launch_ai,
    _locate_event_span,
    _transform_event_block,
    _locate_named_block,
    _replace_named_block,
    _gui_widget_depth1_text,
    _patch_named_block,
    _v303_guard_sov_rb,
    _v303_wrap_leader_role,
    _v304_wrap_leader_role,
)


MAN_DYNAMIC_ADVISOR_CHARS = (
    "MAN_Zheng_Xiaoxu",
    "MAN_Zhang_Jinghui",
    "MAN_Yu_Zhishan",
)

CHI_DYNAMIC_ADVISOR_CHARS = (
    "CHI_Chen_Cheng",
    "CHI_He_Yingqin",
    "CHI_Chen_Shaokun",
    "CHI_Dai_Li",
)

MAN_BROKEN_SMALL_SPRITES = (
    "GFX_idea_Aisin_Gioro_Xiqia",
    "GFX_idea_Masayuki_Yokoyama",
)


def _patch_character_file(fp: Path, forced_chars: set[str], fix_man_sprites: bool) -> bool:
    text, _, nl = _read_text_meta(fp)
    new_text = text

    if fix_man_sprites:
        for bad_sp in MAN_BROKEN_SMALL_SPRITES:
            new_text = new_text.replace(f'"{bad_sp}"', f'"{FALLBACK_MINISTER_SPRITE}"')

    # Iterate top-level character definitions inside characters = { ... } (indented by 1 tab)
    matches = list(re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", new_text))
    for cm in reversed(matches):
        cid = cm.group(1)
        c_open = new_text.index("{", cm.start())
        c_close = _find_matching_brace(new_text, c_open)
        if c_close < 0:
            continue
        cblk = new_text[cm.start() : c_close + 1]
        nc = _strip_comments(cblk)
        is_forced = cid in forced_chars
        has_advisor = bool(re.search(r"\badvisor\s*=\s*\{", nc))
        if not is_forced and not has_advisor:
            continue
        if is_forced:
            updated = _inject_small_into_char_block(cblk, ensure_civilian=True)
        else:
            if re.search(r"\bsmall\s*=", nc):
                continue
            updated = _inject_small_into_char_block(cblk, ensure_civilian=False)
        if updated != cblk:
            new_text = new_text[: cm.start()] + updated + new_text[c_close + 1 :]

    if new_text == text:
        return False
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return True


def _patch_characters_small_portraits(out_mod: Path) -> int:
    cdir = out_mod / "common/characters"
    if not cdir.is_dir():
        return 0
    dyn_targets = _collect_dynamic_advisor_targets(out_mod)
    patched = 0
    for fp in sorted(cdir.glob("*.txt")):
        fname_l = fp.name.lower()
        if fname_l.startswith("dhge_"):
            continue
        forced: set[str] = set(dyn_targets)
        fix_man = False
        if fname_l == "man.txt":
            forced |= set(MAN_DYNAMIC_ADVISOR_CHARS)
            fix_man = True
        elif fname_l == "chi.txt":
            forced |= set(CHI_DYNAMIC_ADVISOR_CHARS)
        if _patch_character_file(fp, forced_chars=forced, fix_man_sprites=fix_man):
            patched += 1
    return patched


def _verify_characters_small_portraits(out_mod: Path) -> list[str]:
    cdir = out_mod / "common/characters"
    if not cdir.is_dir():
        return []
    dyn_targets = _collect_dynamic_advisor_targets(out_mod)
    errs: list[str] = []
    for fp in sorted(cdir.glob("*.txt")):
        fname_l = fp.name.lower()
        if fname_l.startswith("dhge_"):
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"common/characters/{fp.name} must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if fname_l == "man.txt":
            for bad_sp in MAN_BROKEN_SMALL_SPRITES:
                if bad_sp in nc:
                    errs.append(f"Unpatched common/characters/MAN.txt: undefined sprite '{bad_sp}' still present")
        forced = set(dyn_targets)
        if fname_l == "man.txt":
            forced |= set(MAN_DYNAMIC_ADVISOR_CHARS)
        elif fname_l == "chi.txt":
            forced |= set(CHI_DYNAMIC_ADVISOR_CHARS)
        for cm in re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", nc):
            cid = cm.group(1)
            c_open = nc.index("{", cm.start())
            c_close = _find_matching_brace(nc, c_open)
            if c_close < 0:
                continue
            cblk = nc[cm.start() : c_close + 1]
            if cid in forced or re.search(r"\badvisor\s*=\s*\{", cblk):
                if not re.search(r"\bsmall\s*=", cblk):
                    errs.append(f"Unpatched common/characters/{fp.name}: '{cid}' lacks small portrait")
    return errs


def _patch_chief_executive_zh_loc(out_mod: Path) -> int:
    """Fix untranslated English 'Chief Executive' directly in DH replace/traits_l_simp_chinese.yml (avoids replace/ load-order collision)."""
    fp = out_mod / "localisation/simp_chinese/replace/traits_l_simp_chinese.yml"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    old = ' POSITION_Chief_Executive: "§WChief Executive§!"'
    new = ' POSITION_Chief_Executive: "§W执政§!"'
    if old in text:
        _write_text_meta(fp, text.replace(old, new, 1), force_bom=True, nl=nl)
        return 1
    return 0


def _verify_chief_executive_zh_loc(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "localisation/simp_chinese/replace/traits_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/replace/traits_l_simp_chinese.yml missing UTF-8 BOM")
        if 'POSITION_Chief_Executive: "§WChief Executive§!"' in text:
            errs.append("Unpatched traits_l_simp_chinese.yml: POSITION_Chief_Executive still English")
        elif 'POSITION_Chief_Executive: "§W执政§!"' not in text:
            errs.append("traits_l_simp_chinese.yml missing Chinese POSITION_Chief_Executive = 执政")
    return errs

SPA_ZH_IDEA_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    (' SPA_La_Guerra_Civil: "¡La Guerra Civil!"', ' SPA_La_Guerra_Civil: "西班牙内战！"'),
    (
        ' SPA_La_Guerra_Civil_desc: "Spain is engulfed in a brutal civil war, tearing apart families, communities, and the very fabric of the nation. Every resource is devoted to the struggle—factories converted to produce weapons, fields worked by whoever remains, and entire cities turned into battlegrounds.\\n\\nMorale rises and falls with each victory or defeat, but for both sides, there is no turning back. The war will not end until one vision of Spain triumphs completely, no matter the cost."',
        ' SPA_La_Guerra_Civil_desc: "西班牙正深陷残酷的内战之中，家庭、社区与国家肌理都被撕裂。一切资源皆投入厮杀——工厂转产军械，田野只剩留守者耕作，整座整座的城市化为焦土战场。\\n\\n胜负交替牵动着士气起伏，但对双方而言都已没有退路。无论代价几何，唯有其中一方彻底胜出，这场战争才会画上句号。"',
    ),
    (' SPA_Armed_Masses: "Armed Masses"', ' SPA_Armed_Masses: "武装民众"'),
    (' SPA_Disorganised_Command_Structure: "Disorganised Command Structure"', ' SPA_Disorganised_Command_Structure: "混乱的指挥体系"'),
    (' SPA_Popular_Front: "The Popular Front"', ' SPA_Popular_Front: "人民阵线"'),
    (' SPA_No_Pasaran: "¡No Pasarán!"', ' SPA_No_Pasaran: "绝不让他们通过！"'),
    (' SPA_Soviet_Military_Leadership: "Soviet Military Leadership"', ' SPA_Soviet_Military_Leadership: "苏联军事指挥团"'),
    (' SPA_Soviet_Political_Leadership: "Soviet Political Leadership"', ' SPA_Soviet_Political_Leadership: "苏联政治顾问团"'),
    (' SPA_The_Army_Is_With_Us: "The Army Is With Us"', ' SPA_The_Army_Is_With_Us: "军队与我们同在"'),
    (' SPA_The_Church_Is_With_Us: "The Church Is With Us"', ' SPA_The_Church_Is_With_Us: "教会与我们同在"'),
    (' SPA_Military_Power_Struggles: "Military Power Struggles"', ' SPA_Military_Power_Struggles: "军方权力倾轧"'),
    (' SPA_Civil_War_Scars: "Scars of the Civil War"', ' SPA_Civil_War_Scars: "内战创伤"'),
    (' SPA_Disorganized_Army: "Disorganized Army"', ' SPA_Disorganized_Army: "纪律涣散的军队"'),
    (' SPA_Spanish_Civil_War_Modifier: "Roaring Chaos"', ' SPA_Spanish_Civil_War_Modifier: "内战动荡"'),
    (' SPA_Nationalists_Chosen: "Support the Nationalists"', ' SPA_Nationalists_Chosen: "支持国民军"'),
    (' SPA_Republicans_Chosen: "Support the Republicans"', ' SPA_Republicans_Chosen: "支持共和军"'),
    (
        ' SPA_The_Army_Is_With_Us_desc: "The Army is the most powerful institution of the Spanish State after the triumph of the Nationalists in the Civil War. The officer corps, now a key position in the government, has been united by years of Caudillo-led advocacy and protects the principles that brought victory to the Nationalist cause. But the Army’s obligations have not ended with the Francisco Franco’s victory. The Republican opposition has been defeated, but the country is still deeply divided and requires a continued military presence to maintain stability and to prevent the resumption of old political disputes. So long as the Army remains united behind the Nationalist government, it will continue to serve as both the shield of Spain and the foundation upon which the stability of the new order depends."',
        ' SPA_The_Army_Is_With_Us_desc: "在国民军赢得内战之后，军队成为西班牙国最具权势的支柱机构。在考迪罗多年号召下团结起来的军官团身居政府要津，捍卫着为国民军赢得胜利的各项原则。然而军队的使命并未随着佛朗哥的胜利而终结：共和派反对力量虽已败北，全国仍深陷裂痕，亟需持续的军事威慑来维持秩序、防止旧有政治纷争卷土重来。"',
    ),
    (
        ' SPA_The_Church_Is_With_Us_desc: "The Catholic Church emerged from the Civil War as one of the strongest pillars of the new Spanish State. After years of anti-clerical violence, the clergy openly supports our government, regarding it as the defender of the faith and the restorer of Spain\'s traditional values. Religious orders have returned to education, public life has once again come under Catholic influence, and the Church lends its authority to the legitimacy of our rule. In return, the State safeguards its privileges and protects its place within Spanish society. As long as this alliance endures, the Church will remain a powerful force for national unity and resistance against the godless Bolshevism that once threatened to tear Spain apart."',
        ' SPA_The_Church_Is_With_Us_desc: "天主教会历经内战洗礼后，成为新西班牙国最稳固的柱石之一。在多年反教权动荡之后，神职界公开拥护我国政府，视其为信仰的捍卫者与西班牙传统价值的复兴者。修会重返教育体系，公共生活再度回归天主教影响，而国家亦保障教会的特权与社会地位。"',
    ),
    (
        ' SPA_Civil_War_Scars_desc: "The clamour of guns has ceased, but the scars of the Civil War are everywhere in Spain. Communities are shattered, transport and industrial infrastructure is struggling to recover, and millions of families are still carrying the burden of grief. Political divisions run deep, long-held loyalties and animosities are not easily dispelled. While the Nationalists have succeeded in triumph, as difficult as achieving victory in the conflict will be administering a nation tired of prolonged warfare. Reconstruction requires resources that could otherwise strengthen the army or expand industry, while internal security must remain paramount to prevent unrest from flaring up once again. Spain may have emerged united under a single banner, but true stability will take time. Until the wounds of the Civil War begin to heal, the nation cannot fully devote itself to its ambitions abroad."',
        ' SPA_Civil_War_Scars_desc: "枪炮的轰鸣业已沉寂，但内战的伤痕遍布西班牙全境。基层社区支离破碎，交通与工业基础设施艰难复苏，无数家庭仍背负着丧亲之痛。在战争创伤真正愈合之前，国家难以将全部力量投向海外雄图。"',
    ),
    (
        ' SPA_Disorganized_Army_desc: "The Army is in chaos. The rank and file mutiny and desert in large numbers, and those who remain often refuse to go on the offensive. Meanwhile, the military commanders scheme against each other and the government, eager to use their troops for their own selfish gain. There have even been scattered reports of different units fighting each other in open combat. This chaos has left the Army incapable of doing any real military work, much less defending our great nation. We must reassert discipline in the ranks and bring the generals back into line, by force if necessary, before our nation is picked apart."',
        ' SPA_Disorganized_Army_desc: "军队正陷入一片混乱。士兵哗变与逃兵屡禁不止，留守官兵往往拒绝执行进攻命令；与此同时，将领们彼此倾轧、图谋私利，甚至传出不同部队公开火并的报告。我们必须铁腕整肃军纪，将失控的将领重新纳入指挥体系。"',
    ),
)


def _patch_spa_zh_ideas(out_mod: Path) -> int:
    """Translate remaining English Spanish Civil War spirit names/descriptions in SPA_l_simp_chinese.yml."""
    fp = out_mod / "localisation/simp_chinese/SPA_l_simp_chinese.yml"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    for old_ln, new_ln in SPA_ZH_IDEA_REPLACEMENTS:
        if old_ln in new_text:
            new_text = new_text.replace(old_ln, new_ln, 1)
    if new_text != text:
        _write_text_meta(fp, new_text, force_bom=True, nl=nl)
        return 1
    return 0


def _verify_spa_zh_ideas(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "localisation/simp_chinese/SPA_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/SPA_l_simp_chinese.yml missing UTF-8 BOM")
        for old_ln, _ in SPA_ZH_IDEA_REPLACEMENTS:
            if old_ln in text:
                key = old_ln.strip().split(":", 1)[0]
                errs.append(f"Unpatched SPA_l_simp_chinese.yml: {key} still English")
    return errs


# ---------------------------------------------------------------------------
# Patch 15 (v2.1.0 Autonomy Loc): Disambiguate shadowed replace/autonomy_l_*.yml
# ---------------------------------------------------------------------------

_AUTONOMY_REPLACE_LOC_PATCHES: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "localisation/simp_chinese/replace/autonomy_l_simp_chinese.yml",
        (
            (' AUTONOMY_Marionettenstaat: "傀儡国"', ' AUTONOMY_Marionettenstaat: "轴心附庸政权"'),
            (' AUTONOMY_Clique: "军阀"', ' AUTONOMY_Clique: "军阀派系"'),
        ),
    ),
    (
        "localisation/english/replace/autonomy_l_english.yml",
        (
            (' AUTONOMY_Clique: "Clique"', ' AUTONOMY_Clique: "Warlord Clique"'),
        ),
    ),
)


def _patch_autonomy_replace_loc(out_mod: Path) -> int:
    """Update shadowed autonomy keys directly in DH replace/autonomy_l_*.yml (preserves UTF-8 BOM)."""
    patched = 0
    for rel, pairs in _AUTONOMY_REPLACE_LOC_PATCHES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text
        for old_ln, new_ln in pairs:
            if old_ln in new_text:
                new_text = new_text.replace(old_ln, new_ln, 1)
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1
    return patched


def _verify_autonomy_replace_loc(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, pairs in _AUTONOMY_REPLACE_LOC_PATCHES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append(f"{rel} missing UTF-8 BOM")
        for old_ln, new_ln in pairs:
            if old_ln in text:
                key = old_ln.strip().split(":", 1)[0]
                errs.append(f"Unpatched {rel}: {key} still shadowed by legacy duplicate string")
            elif new_ln not in text:
                key = new_ln.strip().split(":", 1)[0]
                errs.append(f"{rel}: missing disambiguated value for {key}")
    return errs


# ---------------------------------------------------------------------------
# Patch 21 (v2.3.0): common/ideologies/00_ideologies.txt — +47 curated historical sub-ideologies
#   Preserves 41/41 existing DH base sub-ideologies -> 88 total (all added carry
#   can_be_randomly_selected = no; 45 localized in DHGE_v230_laws_mio_l_*.yml,
#   2 reuse existing DH base parties_l_*.yml keys: national_bolshevism, metaxism).
# ---------------------------------------------------------------------------

V230_SUBIDEOLOGY_INSERTIONS: dict[str, tuple[tuple[str, str | None], ...]] = {
    "fascist": (
        ("austro_fascism", "85 72 60"),
        ("national_bolshevism", "110 28 32"),
        ("metaxism", "68 78 96"),
        ("showa_statism", "128 38 38"),
        ("esoteric_militarism", "42 36 48"),
        ("national_syndicalism", "96 48 36"),
        ("corporatist_fascism", "82 68 54"),
        ("ustashism", "64 46 42"),
        ("neo_imperial_militarism", "76 62 48"),
        ("integral_nationalism", "72 56 64"),
    ),
    "authoritarian": (
        ("kemalist_etatism", "155 110 92"),
        ("peronism", "105 142 168"),
        ("nasserism", "130 108 78"),
        ("military_junta", "84 94 58"),
        ("oligarchic_republic", "146 146 154"),
        ("guided_democracy", "124 138 148"),
        ("colonial_technocracy", "136 126 108"),
        ("sanationism", "132 104 104"),
        ("salazarism", "98 112 96"),
        ("paternal_autocracy", "122 114 136"),
    ),
    "democratic": (
        ("new_deal_liberalism", "42 112 204"),
        ("market_liberalism", "218 182 58"),
        ("progressive_democracy", "64 148 214"),
        ("one_nation_conservatism", "28 68 158"),
        ("christian_democracy", "54 96 176"),
        ("gaullism", "32 76 146"),
        ("constitutional_monarchism", "74 88 172"),
        ("agrarian_democracy", "92 152 98"),
        ("nordic_social_democracy", "214 96 112"),
        ("radical_republicanism", "196 122 52"),
        ("welfare_liberalism", "78 138 198"),
    ),
    "socialist": (
        ("agrarian_socialism", "184 92 72"),
        ("fabianism", "198 104 98"),
        ("anarcho_syndicalism", "168 44 44"),
        ("guild_socialism", "194 94 84"),
        ("council_communism", "186 58 62"),
        ("baathism_left", "162 88 64"),
        ("reformist_socialism", "218 106 96"),
        ("popular_frontism", "204 82 88"),
    ),
    "communist": (
        ("titoism", "166 42 46"),
        ("bukharinism", "188 66 52"),
        ("eurocommunism", "196 62 76"),
        ("hoxhaism", "132 18 22"),
        ("khrushchevism", "174 48 38"),
        ("leninism_orthodox", "168 20 20"),
        ("left_communism", "158 32 42"),
        ("guevarism", "172 34 26"),
    ),
}


def _patch_v230_curated_subideologies(out_mod: Path) -> int:
    fp = out_mod / "common/ideologies/00_ideologies.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    orig = text
    for group, entries in V230_SUBIDEOLOGY_INSERTIONS.items():
        m_grp = re.search(rf"(?m)^\t{group}\s*=\s*\{{", text)
        if not m_grp:
            continue
        grp_end = _find_matching_brace(text, m_grp.end() - 1)
        if grp_end < 0:
            continue
        m_types = re.search(r"(?m)^\t\ttypes\s*=\s*\{", text[m_grp.start() : grp_end])
        if not m_types:
            continue
        types_open = m_grp.start() + m_types.end() - 1
        types_close = _find_matching_brace(text, types_open)
        if types_close < 0:
            continue
        types_body = text[types_open:types_close]
        types_body_nc = _strip_comments(types_body)
        add_chunks: list[str] = []
        for sub_id, rgb in entries:
            if re.search(rf"(?m)^\t\t\t{re.escape(sub_id)}\s*=\s*\{{", types_body_nc):
                continue
            if rgb:
                add_chunks.append(
                    f"\t\t\t{sub_id} = {{\n"
                    f"\t\t\t\tcan_be_randomly_selected = no\n"
                    f"\t\t\t\tcolor = {{ {rgb} }}\n"
                    f"\t\t\t}}\n"
                )
            else:
                add_chunks.append(
                    f"\t\t\t{sub_id} = {{\n"
                    f"\t\t\t\tcan_be_randomly_selected = no\n"
                    f"\t\t\t}}\n"
                )
        if add_chunks:
            marker = "\t\t\t# [Shattered Dawn v2.3.0] Curated historical sub-ideologies\n"
            prefix = "" if marker in types_body else marker
            insert_at = text.rfind("\n", types_open, types_close)
            insert_pos = insert_at + 1 if insert_at != -1 else types_close
            text = text[:insert_pos] + prefix + "".join(add_chunks) + text[insert_pos:]
    if text != orig:
        assert _check_braces_balanced(text), "common/ideologies/00_ideologies.txt brace balance failed"
        _write_text_meta(fp, text, force_bom=False, nl=nl)
        return 1
    return 0


def _verify_v230_curated_subideologies(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/ideologies/00_ideologies.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/ideologies/00_ideologies.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/ideologies/00_ideologies.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    for group, entries in V230_SUBIDEOLOGY_INSERTIONS.items():
        m_grp = re.search(rf"(?m)^\t{group}\s*=\s*\{{", nc)
        if not m_grp:
            continue
        grp_end = _find_matching_brace(nc, m_grp.end() - 1)
        if grp_end < 0:
            continue
        m_types = re.search(r"(?m)^\t\ttypes\s*=\s*\{", nc[m_grp.start() : grp_end])
        if not m_types:
            continue
        types_open = m_grp.start() + m_types.end() - 1
        types_close = _find_matching_brace(nc, types_open)
        if types_close < 0:
            continue
        types_body = nc[types_open:types_close]
        missing = [
            sub_id
            for sub_id, _ in entries
            if not re.search(rf"(?m)^\t\t\t{re.escape(sub_id)}\s*=\s*\{{", types_body)
        ]
        if missing:
            errs.append(
                f"Unpatched common/ideologies/00_ideologies.txt: group '{group}' missing {len(missing)} sub-ideologies ({', '.join(missing[:5])})"
            )
    return errs


# ---------------------------------------------------------------------------
# Patch 30 (v2.5.0): history/countries/*.txt (16 DH-base non-overridden tags)
#   Idempotently inject 37 recruit_character entries (19 scientists + 18 advisors)
#   into history files (required by HOI4 1.20 engine; runtime recruit_character forbidden).
# ---------------------------------------------------------------------------

V250_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/POL - Poland.txt",
        "recruit_character = POL_Zygmunt_Berling",
        (
            "DHGE_sci_POL_Marian_Rejewski",
            "DHGE_sci_POL_Zygmunt_Pulawski",
            "DHGE_sci_POL_Stefan_Banach",
            "DHGE_v250_POL_Stanislaw_Sosabowski",
            "DHGE_v250_POL_Zygmunt_Bohusz_Szyszko",
            "DHGE_v250_POL_Stefan_Frankowski",
            "DHGE_v250_POL_Xawery_Czernicki",
            "DHGE_v250_POL_Wlodzimierz_Steyer",
            "DHGE_v250_POL_Stanislaw_Mikolajczyk",
            "DHGE_v250_POL_Edward_Raczynski",
            "DHGE_v250_POL_Stanislaw_Ujejski",
        ),
    ),
    (
        "history/countries/TUR - Turkey.txt",
        "recruit_character = TUR_Sukru_Saracoglu",
        (
            "DHGE_sci_TUR_Nuri_Demirag",
            "DHGE_sci_TUR_Cahit_Arf",
            "DHGE_v250_TUR_Fahrettin_Altay",
            "DHGE_v250_TUR_Kazim_Orbay",
            "DHGE_v250_TUR_Salih_Omurtak",
            "DHGE_v250_TUR_Sukru_Okan",
            "DHGE_v250_TUR_Sadik_Altincan",
            "DHGE_v250_TUR_Ali_Fuat_Cebesoy",
            "DHGE_v250_TUR_Adnan_Menderes",
            "DHGE_v250_TUR_Hasan_Saka",
            "DHGE_v250_TUR_Saffet_Arikan",
            "DHGE_v250_TUR_Sabiha_Gokcen",
        ),
    ),
    (
        "history/countries/CAN - Canada.txt",
        "recruit_character = CAN_Harry_DeWolf",
        ("DHGE_sci_CAN_George_Volkoff",),
    ),
    (
        "history/countries/AST - Australia.txt",
        "recruit_character = AST_Harold_Farncomb",
        ("DHGE_sci_AST_Mark_Oliphant",),
    ),
    (
        "history/countries/SWE - Sweden.txt",
        "recruit_character = SWE_Jens_Stefenson",
        ("DHGE_sci_SWE_Lise_Meitner",),
    ),
    (
        "history/countries/HOL - Holland.txt",
        "recruit_character = HOL_Pieter_Sjoerds_Gerbrandy",
        ("DHGE_sci_HOL_Anthony_Fokker",),
    ),
    (
        "history/countries/BEL - Belgium.txt",
        "recruit_character = BEL_Georges_Timmermans",
        ("DHGE_sci_BEL_Georges_Lemaitre",),
    ),
    (
        "history/countries/SWI - Switzerland.txt",
        "recruit_character = SWI_Ernst_Wetter",
        ("DHGE_sci_SWI_Wolfgang_Pauli",),
    ),
    (
        "history/countries/CZE - Czechia.txt",
        "recruit_character = CZE_Zdenek_Fierlinger",
        ("DHGE_sci_CZE_Georg_Placzek",),
    ),
    (
        "history/countries/HUN - Hungary.txt",
        "recruit_character = HUN_Zoltan_Tildy",
        ("DHGE_sci_HUN_John_von_Neumann",),
    ),
    (
        "history/countries/ROM - Romania.txt",
        "recruit_character = ROM_Petru_Groza",
        ("DHGE_sci_ROM_Henri_Coanda",),
    ),
    (
        "history/countries/FIN - Finland.txt",
        "recruit_character = FIN_Woldemar_Hagglund",
        ("DHGE_sci_FIN_Aimo_Lahti",),
    ),
    (
        "history/countries/YUG - Yugoslavia.txt",
        "recruit_character = YUG_Arso_Jovanovic",
        ("DHGE_sci_YUG_Pavle_Savic",),
    ),
    (
        "history/countries/BRA - Brazil.txt",
        "recruit_character = BRA_Augusto_Rademaker",
        ("DHGE_sci_BRA_Cesar_Lattes",),
    ),
    (
        "history/countries/ARG - Argentina.txt",
        "recruit_character = ARG_Alberto_Teisaire",
        ("DHGE_sci_ARG_Enrique_Gaviola",),
    ),
    (
        "history/countries/RAJ - India.txt",
        "recruit_character = RAJ_Victor_Hope",
        ("DHGE_sci_RAJ_Homi_Bhabha",),
    ),
)

V250_CHAR_PATCH_MARKER = "# [Shattered Dawn v2.5.0 Patch 30] Scientists & Advisors"


def _patch_v250_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V250_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [cid for cid in char_ids if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V250_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V250_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v250_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V250_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 30] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 30] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 30] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 34 (v2.8.0): history/countries/*.txt (17 DH-base non-overridden tags)
#   Idempotently inject 95 recruit_character entries (6 China collab + 89 minor
#   officers/advisors; remaining 32 live in 8 mod/history/countries/*.txt)
#   so all 127 DHGE_v280_* characters are recruited at startup.
# ---------------------------------------------------------------------------

V280_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/EHB - East Hebei.txt",
        "recruit_character = EHB_Wang_Kemin",
        (
            "DHGE_v280_EHB_Zhang_Yantian",
            "DHGE_v280_EHB_Li_Yunfeng",
            "DHGE_v280_EHB_Wang_Xitong",
        ),
    ),
    (
        "history/countries/MEN - Mengjiang.txt",
        "recruit_character = MEN_Namnansuren",
        (
            "DHGE_v280_MEN_Jodbajab",
            "DHGE_v280_MEN_Altanochir",
            "DHGE_v280_MEN_Wu_Heling",
        ),
    ),
    (
        "history/countries/PHI - Philippines.txt",
        "recruit_character = PHI_Frank_Murphy",
        (
            "DHGE_v280_PHI_Basilio_Valdes",
            "DHGE_v280_PHI_Mateo_Capinpin",
            "DHGE_v280_PHI_Fidel_Segundo",
            "DHGE_v280_PHI_Guillermo_Francisco",
            "DHGE_v280_PHI_Jose_Andrada",
            "DHGE_v280_PHI_Jesus_Villamor",
        ),
    ),
    (
        "history/countries/SIA - Siam.txt",
        "recruit_character = SIA_Plaek_Phibunsongkhram",
        (
            "DHGE_v280_SIA_Charun_Rattanakun",
            "DHGE_v280_SIA_Phin_Choonhavan",
            "DHGE_v280_SIA_Sarit_Thanarat",
            "DHGE_v280_SIA_Mangkon_Phromyothi",
            "DHGE_v280_SIA_Sindhu_Kamalanavin",
            "DHGE_v280_SIA_Fuen_Ronnaphagrad",
        ),
    ),
    (
        "history/countries/DEI - Dutch East Indies.txt",
        "recruit_character = DEI_Hubertus_van_Mook",
        (
            "DHGE_v280_DEI_Gerardus_Berenschot",
            "DHGE_v280_DEI_Wybrandus_Schilling",
            "DHGE_v280_DEI_Pierre_Pesman",
            "DHGE_v280_DEI_Gustav_Ilgen",
            "DHGE_v280_DEI_Conrad_Helfrich",
            "DHGE_v280_DEI_Ludolph_van_Oyen",
        ),
    ),
    (
        "history/countries/VIN - Vietnam.txt",
        "recruit_character = VIN_Tran_Trong_Kim",
        (
            "DHGE_v280_VIN_Eugene_Mordant",
            "DHGE_v280_VIN_Gabriel_Sabattier",
            "DHGE_v280_VIN_Hoang_Van_Thai",
            "DHGE_v280_VIN_Nguyen_Binh",
            "DHGE_v280_VIN_Vuong_Thua_Vu",
            "DHGE_v280_VIN_Pham_Van_Dong",
        ),
    ),
    (
        "history/countries/MON - Mongolia.txt",
        "recruit_character = MON_Anandyn_Amar",
        (
            "DHGE_v280_MON_Khorloogiin_Choibalsan",
            "DHGE_v280_MON_Gelegdorjiin_Demid",
            "DHGE_v280_MON_Jamjangiin_Lhagvasuren",
            "DHGE_v280_MON_Batyn_Dorj",
            "DHGE_v280_MON_Lodongiin_Dandar",
            "DHGE_v280_MON_Yumjaagiin_Tsedenbal",
        ),
    ),
    (
        "history/countries/TIB - Tibet.txt",
        "recruit_character = TIB_Thubten_Gyatso",
        (
            "DHGE_v280_TIB_Tsarong_Dazang",
            "DHGE_v280_TIB_Ngabo_Ngawang",
            "DHGE_v280_TIB_Trimon_Norbu",
            "DHGE_v280_TIB_Khyung_Ram",
            "DHGE_v280_TIB_Lhalu_Tsewang",
            "DHGE_v280_TIB_Shakabpa_Wangchuk",
        ),
    ),
    (
        "history/countries/PRU - Peru.txt",
        "recruit_character = PRU_Manuel_Prado_Ugarteche",
        (
            "DHGE_v280_PRU_Eloy_Ureta",
            "DHGE_v280_PRU_Manuel_Odria",
            "DHGE_v280_PRU_Luis_Vinatea",
            "DHGE_v280_PRU_Antonio_Silva",
            "DHGE_v280_PRU_Federico_Diaz_Dulanto",
            "DHGE_v280_PRU_Jose_Quinones",
        ),
    ),
    (
        "history/countries/VEN - Venezuela.txt",
        "recruit_character = VEN_Isaias_Medina_Angarita",
        (
            "DHGE_v280_VEN_Eleazar_Lopez_Contreras",
            "DHGE_v280_VEN_Marcos_Perez_Jimenez",
            "DHGE_v280_VEN_Carlos_Delgado_Chalbaud",
            "DHGE_v280_VEN_Luis_Llovera_Paez",
            "DHGE_v280_VEN_Wolfgang_Larrazabal",
            "DHGE_v280_VEN_Arturo_Uslar_Pietri",
        ),
    ),
    (
        "history/countries/COL - Colombia.txt",
        "recruit_character = COL_Gustavo_Rojas_Pinilla",
        (
            "DHGE_v280_COL_Efrain_Rojas",
            "DHGE_v280_COL_Alfredo_Vazquez_Cobo",
            "DHGE_v280_COL_German_Ocampo",
            "DHGE_v280_COL_Alberto_Ruiz_Novoa",
            "DHGE_v280_COL_Ruben_Piedrahita",
            "DHGE_v280_COL_Eduardo_Santos",
        ),
    ),
    (
        "history/countries/CHL - Chile.txt",
        "recruit_character = CHL_Escudero_Oscar_Otarola",
        (
            "DHGE_v280_CHL_Carlos_Fuentes_Rabe",
            "DHGE_v280_CHL_Ariosto_Herrera",
            "DHGE_v280_CHL_Alfredo_Portales",
            "DHGE_v280_CHL_Guillermo_Barrios_Tirado",
            "DHGE_v280_CHL_Olegario_Reyes",
            "DHGE_v280_CHL_Arturo_Merino_Benitez",
        ),
    ),
    (
        "history/countries/EGY - Egypt.txt",
        "recruit_character = EGY_Abdel_Hakim_Amer",
        (
            "DHGE_v280_EGY_Ibrahim_Atallah",
            "DHGE_v280_EGY_Ahmed_Ali_al_Mwawi",
            "DHGE_v280_EGY_Muhammad_Haidar",
            "DHGE_v280_EGY_Saad_el_Shazly",
            "DHGE_v280_EGY_Mahmoud_Hamza",
            "DHGE_v280_EGY_Abdel_Latif_Boghdadi",
        ),
    ),
    (
        "history/countries/SAU - Saudi Arabia.txt",
        "recruit_character = SAU_Saud_al_Saud",
        (
            "DHGE_v280_SAU_Faisal_bin_Abdulaziz",
            "DHGE_v280_SAU_Mansour_bin_Abdulaziz",
            "DHGE_v280_SAU_Khalid_bin_Luway",
            "DHGE_v280_SAU_Saeed_al_Kurdi",
            "DHGE_v280_SAU_Abdullah_bin_Faisal",
            "DHGE_v280_SAU_Abdullah_al_Sulaiman",
        ),
    ),
    (
        "history/countries/POR - Portugal.txt",
        "recruit_character = POR_Jose_Vicente_de_Freitas",
        (
            "DHGE_v280_POR_Anibal_Passos_e_Sousa",
            "DHGE_v280_POR_Julio_Botelho_Moniz",
            "DHGE_v280_POR_Raul_Esteves",
            "DHGE_v280_POR_Jose_Beleza_Ferraz",
            "DHGE_v280_POR_Manuel_Ortigao_Bettencourt",
            "DHGE_v280_POR_Alfredo_Sintra",
        ),
    ),
    (
        "history/countries/DEN - Denmark.txt",
        "recruit_character = DEN_William_Wain_Prior",
        (
            "DHGE_v280_DEN_Ebbe_Gortz",
            "DHGE_v280_DEN_Erik_With",
            "DHGE_v280_DEN_Erik_Moller",
            "DHGE_v280_DEN_Hans_Rolsted",
            "DHGE_v280_DEN_Hjalmar_Rechnitzer",
            "DHGE_v280_DEN_Aage_Vedel",
        ),
    ),
    (
        "history/countries/IRE - Ireland.txt",
        "recruit_character = IRE_Michael_Costello",
        (
            "DHGE_v280_IRE_Michael_Brennan",
            "DHGE_v280_IRE_Hugo_MacNeill",
            "DHGE_v280_IRE_Liam_Archer",
            "DHGE_v280_IRE_Sean_MacEoin",
            "DHGE_v280_IRE_Jeremiah_Muirhead",
        ),
    ),
)

V280_CHAR_PATCH_MARKER = "# [Shattered Dawn v2.8.0 Patch 34] Minor & Collab Characters"


def _patch_v280_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V280_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V280_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V280_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v280_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V280_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 34] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 34] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid
                for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 34] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 35 (v3.0.0): history/countries/*.txt (9 DH-base non-overridden tags)
# Recruit 13 iconic postwar / Cold War statesmen defined in
# mod/common/characters/DHGE_v300_coldwar_leaders.txt (advisor-only, gated on
# date > 1945.1.1 or DHGE_act2_active so 1933 heads of state stay untouched).
# Runs AFTER Patch 30 (RAJ/POL/YUG) and Patch 34 (EGY) so anchors exist on
# both clean standalone rebuilds and incremental re-runs.
# ---------------------------------------------------------------------------
V300_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/RAJ - India.txt",
        "recruit_character = DHGE_sci_RAJ_Homi_Bhabha",
        (
            "DHGE_v300_RAJ_Jawaharlal_Nehru",
            "DHGE_v300_RAJ_Vallabhbhai_Patel",
        ),
    ),
    (
        "history/countries/PAK - Pakistan.txt",
        "recruit_character = PAK_Muhammad_Ali_Jinnah",
        (
            "DHGE_v300_PAK_Muhammad_Ali_Jinnah",
            "DHGE_v300_PAK_Liaquat_Ali_Khan",
        ),
    ),
    (
        "history/countries/ISR - Israel.txt",
        "recruit_character = ISR_Chaim_Weizmann",
        (
            "DHGE_v300_ISR_David_Ben_Gurion",
        ),
    ),
    (
        "history/countries/EGY - Egypt.txt",
        "recruit_character = DHGE_v280_EGY_Abdel_Latif_Boghdadi",
        (
            "DHGE_v300_EGY_Gamal_Abdel_Nasser",
            "DHGE_v300_EGY_Anwar_Sadat",
        ),
    ),
    (
        "history/countries/CUB - Cuba.txt",
        "recruit_character = CUB_Fidel_Castro",
        (
            "DHGE_v300_CUB_Fidel_Castro",
            "DHGE_v300_CUB_Che_Guevara",
        ),
    ),
    (
        "history/countries/COG - Congo-Leopoldville.txt",
        "recruit_character = COG_Pierre_Ryckmans",
        (
            "DHGE_v300_COG_Patrice_Lumumba",
        ),
    ),
    (
        "history/countries/POL - Poland.txt",
        "recruit_character = DHGE_v250_POL_Stanislaw_Ujejski",
        (
            "DHGE_v300_POL_Wladyslaw_Gomulka",
        ),
    ),
    (
        "history/countries/YUG - Yugoslavia.txt",
        "recruit_character = DHGE_sci_YUG_Pavle_Savic",
        (
            "DHGE_v300_YUG_Josip_Broz_Tito",
        ),
    ),
    (
        "history/countries/INS - Indonesia.txt",
        "recruit_character = INS_Sukarno",
        (
            "DHGE_v300_INS_Sukarno",
        ),
    ),
)

V300_CHAR_PATCH_MARKER = "# [Shattered Dawn v3.0.0 Patch 35] Cold War Postwar Characters"


def _patch_v300_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V300_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V300_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V300_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v300_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V300_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 35] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 35] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid
                for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 35] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 36 (v3.0.1): history/countries/{SOM,ERI}.txt (base-only DH files)
# Recruit historical 1933-1935 Italian colonial governors defined in
# mod/common/characters/DHGE_v301_colonial_governors.txt (replaces random
# 1960s Somali leader Cabdulqaadir Cismaan Guled when SOM/ERI are ITA subjects).
# First-recruited governor (Rava / Astuto) is also explicitly promoted via
# promote_character = { character = ... ideology = fascism } in on_startup.
# ---------------------------------------------------------------------------
V301_COLONIAL_GOVERNORS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/SOM - Somalia.txt",
        "# Characters\n#######################",
        (
            "DHGE_v301_SOM_Maurizio_Rava",
            "DHGE_v301_SOM_Rodolfo_Graziani",
        ),
    ),
    (
        "history/countries/ERI - Eritrea.txt",
        "# Characters\n#######################",
        (
            "DHGE_v301_ERI_Riccardo_Astuto",
            "DHGE_v301_ERI_Emilio_De_Bono",
        ),
    ),
    # v3.0.2 extension: 8 historical colonial governors across 4 base-only tags
    (
        "history/countries/SUD - Sudan.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_SUD_John_Maffey",
            "DHGE_v302_SUD_Stewart_Symes",
        ),
    ),
    (
        "history/countries/PAL - Palestine.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_PAL_Arthur_Wauchope",
            "DHGE_v302_PAL_Harold_MacMichael",
        ),
    ),
    (
        "history/countries/NGA - Nigeria.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_NGA_Donald_Cameron",
            "DHGE_v302_NGA_Bernard_Bourdillon",
        ),
    ),
    (
        "history/countries/RIF - Rif.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_RIF_Luciano_Lopez_Ferrer",
            "DHGE_v302_RIF_Juan_Moles",
        ),
    ),
)

V301_GOV_PATCH_MARKER = "# [Shattered Dawn v3.0.1 Patch 36] 1933-1935 Italian Colonial Governors"


def _patch_v301_colonial_governors(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V301_COLONIAL_GOVERNORS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V301_GOV_PATCH_MARKER not in text:
            inject_lines.append(V301_GOV_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"[Patch 36] {rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v301_colonial_governors(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, _anchor, char_ids in V301_COLONIAL_GOVERNORS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 36] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 36] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
        ]
        if missing:
            errs.append(f"[Patch 36] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 44 (v3.0.2): history/countries/SWI - Switzerland.txt — 1943-1950 presidents
# ---------------------------------------------------------------------------
V302_SWI_PRESIDENTS: tuple[str, ...] = (
    "SWI_Enrico_Celio",
    "SWI_Walther_Stampfli",
    "SWI_Eduard_von_Steiger",
    "SWI_Karl_Kobelt",
    "SWI_Ernst_Nobs",
    "SWI_Max_Petitpierre",
)
V302_SWI_MARKER = "# [Shattered Dawn v3.0.2] Recruit 1943-1950 Swiss Federal Presidents defined in common/characters/SWI.txt"


def _patch_v302_swi_presidents(out_mod: Path) -> int:
    fp = out_mod / "history/countries/SWI - Switzerland.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    anchor = "recruit_character = SWI_Ernst_Wetter"
    if anchor not in text:
        return 0
    missing = [
        cid for cid in V302_SWI_PRESIDENTS
        if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
    ]
    if not missing and not has_bom:
        return 0
    if missing:
        lines = [anchor]
        if V302_SWI_MARKER not in text:
            lines.append(V302_SWI_MARKER)
        lines.extend(f"recruit_character = {cid}" for cid in missing)
        new_text = text.replace(anchor, "\n".join(lines), 1)
    else:
        new_text = text
    assert _check_braces_balanced(new_text), "[Patch 44] SWI - Switzerland.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_swi_presidents(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "history/countries/SWI - Switzerland.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if "SWI_Ernst_Wetter" not in text:
        return errs
    if has_bom:
        errs.append("[Patch 44] history/countries/SWI - Switzerland.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 44] history/countries/SWI - Switzerland.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    missing = [
        cid for cid in V302_SWI_PRESIDENTS
        if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
    ]
    if missing:
        errs.append(f"[Patch 44] SWI - Switzerland.txt missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 70 (v3.0.3): Wrap 14 duplicate add_country_leader_role sites across
#   9 base event files (UI Patch F: USA, SIA, FRA, JAP, NOR, ENG, PRC, FIN, AST).
#   Strips UTF-8 BOM from events/AST_events.txt.
# ---------------------------------------------------------------------------

V303_LEADER_ROLE_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "events/USA_events.txt",
        "USA_Franklin_D_Roosevelt",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = USA_Franklin_D_Roosevelt\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = USA_Franklin_D_Roosevelt_desc\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = { POSITION_President SUBIDEOLOGY_Social_Liberalism }\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/SIA_events.txt",
        "SIA_Phraya_Phahonphonphayuhasena",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = SIA_Phraya_Phahonphonphayuhasena\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_Old_General\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/SIA_events.txt",
        "SIA_Plaek_Phibunsongkhram",
        "military_dictatorship",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = SIA_Plaek_Phibunsongkhram\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = military_dictatorship\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Military_Dictatorship\n"
        "\t\t\t\t\tL_Scheming_General\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FRA_events.txt",
        "FRA_Gaston_Doumergue",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tCharacter = FRA_Gaston_Doumergue\n"
        "\t\t\tPromote_leader = yes\n"
        "\t\t\tCountry_leader = {\n"
        "\t\t  \t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President_du_Conseil\n"
        "\t\t\t\t\tL_Gastounet\n"
        "\t\t\t\t\tL_Bad_Health\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/JAP_events.txt",
        "JAP_Keisuke_Okada",
        "authoritarian_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = JAP_Keisuke_Okada\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = JAP_Keisuke_Okada_desc\n"
        "\t\t\t\tideology = authoritarian_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Authoritarian_Conservatism\n"
        "\t\t\t\t\tL_Old_Admiral\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/JAP_events.txt",
        "JAP_Fumimaro_Konoe",
        "authoritarian_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = JAP_Fumimaro_Konoe\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = authoritarian_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Authoritarian_Conservatism\n"
        "\t\t\t\t\tL_Political_Protege\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/NOR_events.txt",
        "NOR_Johan_Nygaardsvold",
        "social_democracy",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = NOR_Johan_Nygaardsvold\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_democracy\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Democracy\n"
        "\t\t\t\t\tL_Ambitious_Union_Boss\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/ENG_events.txt",
        "ENG_Neville_Chamberlain",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = ENG_Neville_Chamberlain\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_The_Pacifier\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/ENG_events.txt",
        "ENG_Stanley_Baldwin",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = ENG_Stanley_Baldwin\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = ENG_Stanley_Baldwin_desc\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_Naive_Optimist\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/PRC_events.txt",
        "PRC_Mao_Zedong",
        "maoism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = PRC_Mao_Zedong\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = maoism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Chairman\n"
        "\t\t\t\t\tSUBIDEOLOGY_Maoism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FIN_events.txt",
        "FIN_Kyosti_Kallio",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = FIN_Kyosti_Kallio\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Liberalism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FIN_events.txt",
        "FIN_Risto_Ryti",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = FIN_Risto_Ryti\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Liberalism\n"
        "\t\t\t\t\tL_Pragmatic_Statesman\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_Robert_Menzies",
        "social_conservatism",
        "\t\t\t}\n\t\t}\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = AST_Robert_Menzies\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_Robert_Menzies",
        "social_conservatism",
        "\t\t\tname = AST_democratic_party\n\t\t}\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = AST_Robert_Menzies\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
)


def _patch_v303_duplicate_country_leader_role_guards(out_mod: Path) -> int:
    changed = 0
    by_file: dict[str, list[tuple[str, str, str, str]]] = {}
    for rel, char, subideo, prefix, block in V303_LEADER_ROLE_SPECS:
        by_file.setdefault(rel, []).append((char, subideo, prefix, block))
    for rel, items in by_file.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        new_text = text
        for char, subideo, prefix, block in items:
            needle = prefix + block
            wrapped = _v303_wrap_leader_role(char, subideo, prefix, block)
            if wrapped in new_text:
                continue
            if needle in new_text:
                new_text = new_text.replace(needle, wrapped, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), f"[Patch 70] {rel} brace balance failed"
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v303_duplicate_country_leader_role_guards(out_mod: Path) -> list[str]:
    errs: list[str] = []
    by_file: dict[str, list[tuple[str, str, str, str]]] = {}
    for rel, char, subideo, prefix, block in V303_LEADER_ROLE_SPECS:
        by_file.setdefault(rel, []).append((char, subideo, prefix, block))
    for rel, items in by_file.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 70] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 70] {rel} has unbalanced braces")
            continue
        for char, subideo, prefix, block in items:
            if (prefix + block) in text:
                errs.append(f"[Patch 70] {rel} still has unguarded add_country_leader_role for {char} ({subideo})")
    return errs
