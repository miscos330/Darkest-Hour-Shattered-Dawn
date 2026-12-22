"""Lane V1 (adversarial text review): regression tests for the defects fixed after the phase-2 text rewrite.

Each scanner has a failing and a passing fixture, followed by live-tree assertions.
Run: python -X utf8 -m unittest tools/test_v670_V1.py
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "mod" / "localisation"
ZH, EN = LOC / "simp_chinese", LOC / "english"
sys.path.insert(0, str(ROOT / "tools"))

LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"(.*)"[ \t]*(?:#[^"]*)?$')


def read_loc(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = LOC_RE.match(line)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def dhge_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.yml") if p.name.startswith("DHGE"))


def strip_codes(text: str) -> str:
    """Drop scripted loc, colour codes, icons and $vars$ so only reader-visible words remain."""
    return re.sub(r"\[[^\]]*\]|§.|£[^£]*£|\$[^$]*\$|\\n", "", text)


# ---------------------------------------------------------------- scanners
ACT_CN = re.compile(r"第[一二三四]幕|[二三四]幕变局|冷战三幕|四幕历史")
ACT_EN = re.compile(r"\bAct[ -](?:I{1,3}|IV|[1-4])\b|\b(?:second|third|fourth) act\b|\bACT-I\b")


def act_jargon(text: str, lang: str) -> list[str]:
    """Act numbering is an internal structure term; players see the period instead."""
    return (ACT_CN if lang == "zh" else ACT_EN).findall(text)


LATIN_RUN = re.compile(r"[A-Za-z]{4,}")


def latin_in_chinese(text: str) -> list[str]:
    """An English country name left inside Chinese text (generator fallback to the English name)."""
    return LATIN_RUN.findall(strip_codes(text))


DUP_WORD = re.compile(r"\b(The|the|a|an|of|to|and|in)\s+\1\b")


def doubled_word(text: str) -> list[str]:
    return [m.group(0) for m in DUP_WORD.finditer(text)]


STATE_ID = re.compile(r"[一-鿿][（(]\s*(?:州)?\s*\d{2,4}\s*[)）]")
YEAR_ATTR = re.compile(r"[（(]\s*1[89]\d\d\s*[)）]")


def bracketed_state_ids(text: str) -> list[str]:
    """Place name followed by a bracketed number; years in brackets are quotation dates, not IDs."""
    return [m.group(0) for m in STATE_ID.finditer(text) if not YEAR_ATTR.search(m.group(0)[1:])]


# ---------------------------------------------------------------- fixtures
class ScannerFixtures(unittest.TestCase):
    def test_act_jargon(self):
        self.assertTrue(act_jargon("步入第二幕：绥靖的黄昏与重整", "zh"))
        self.assertTrue(act_jargon("Enter Act II: Twilight of Appeasement", "en"))
        self.assertTrue(act_jargon("the heroic third act of its struggle", "en"))
        self.assertFalse(act_jargon("绥靖的黄昏与重整", "zh"))
        self.assertFalse(act_jargon("The act was signed in 1934. Enabling Act passes.", "en"))

    def test_latin_in_chinese(self):
        self.assertTrue(latin_in_chinese("扶植People's Democratic Republic of Yemen"))
        self.assertFalse(latin_in_chinese("扶植也门人民民主共和国，政体与[ROOT.GetNameDef]相同。§Y3§!"))

    def test_doubled_word(self):
        self.assertTrue(doubled_word("The The Long Telegram arrives"))
        self.assertFalse(doubled_word("The Long Telegram arrives"))

    def test_state_ids(self):
        self.assertTrue(bracketed_state_ids("全面整修海参崴（408）大型修船机械车间"))
        self.assertFalse(bracketed_state_ids("全面整修海参崴大型修船机械车间"))
        self.assertFalse(bracketed_state_ids("——温斯顿·丘吉尔（1940）"))


# ---------------------------------------------------------------- live tree
class LiveActJargon(unittest.TestCase):
    def test_no_act_numbers_in_dhge_text(self):
        bad = []
        for root, lang in ((ZH, "zh"), (EN, "en")):
            for p in dhge_files(root):
                bad += [(p.name, k) for k, v in read_loc(p).items() if act_jargon(v, lang)]
        self.assertEqual(bad, [])


class LiveHistory(unittest.TestCase):
    def test_tripartite_pact_signed_in_berlin(self):
        zh = read_loc(ZH / "DHGE_jap_v13_l_simp_chinese.yml")["DHGE_JAP_matsuoka_tripartite_pact_desc"]
        en = read_loc(EN / "DHGE_jap_v13_l_english.yml")["DHGE_JAP_matsuoka_tripartite_pact_desc"]
        self.assertIn("在柏林签署《三国同盟条约》", zh)
        self.assertIn("来栖三郎", zh)
        self.assertIn("in Berlin", en)
        self.assertIn("Kurusu", en)

    def test_weimar_has_no_federal_court_or_prussian_police(self):
        zh, en = read_loc(ZH / "DHGE_wei_l_simp_chinese.yml"), read_loc(EN / "DHGE_wei_l_english.yml")
        self.assertNotIn("联邦宪法法院", zh["DHGE_wei_constitutional_court"] + zh["DHGE_wei_constitutional_court_desc"])
        self.assertNotIn("Federal Constitutional Court", en["DHGE_wei_constitutional_court_desc"])
        self.assertNotIn("普鲁士警", zh["DHGE_wei_defend_constitution_desc"])
        self.assertNotIn("Prussian police", en["DHGE_wei_defend_constitution_desc"])
        self.assertNotRegex(zh["DHGE_wei_defend_constitution_desc"], r"\d+\s*国策|大树")
        self.assertEqual(zh["DHGE_wei_defend_constitution"], "保卫魏玛宪法")

    def test_grandi_vote_is_19_to_8(self):
        zh, en = read_loc(ZH / "DHGE_ita_v13_l_simp_chinese.yml"), read_loc(EN / "DHGE_ita_v13_l_english.yml")
        vals = list(zh.values()) + list(en.values())
        self.assertEqual([v for v in vals if re.search(r"19:7|19 to 7|19 比 7|19比7|十九比七|七票反对", v)], [])
        self.assertTrue(zh["DHGE_ITA_grandi_motion_19_7_desc"].startswith("1943年7月24日晚"))
        self.assertIn("19 to 8", en["DHGE_ITA_grandi_motion_19_7_desc"])

    def test_dropped_dates_are_back_in_descriptions(self):
        zh = read_loc(ZH / "DHGE_eng_v12_l_simp_chinese.yml")
        en = read_loc(EN / "DHGE_eng_v12_l_english.yml")
        self.assertTrue(zh["DHGE_ENG_guarantee_of_poland_desc"].startswith("1939年3月31日，"))
        self.assertTrue(en["DHGE_ENG_guarantee_of_poland_desc"].startswith("March 31, 1939: "))
        baltic = read_loc(ZH / "DHGE_baltic_l_simp_chinese.yml")
        self.assertTrue(baltic["DHGE_BALTIC_1939_memel_ultimatum_crisis_desc"].startswith("1939年3月22日，"))


class LivePuppets(unittest.TestCase):
    def test_no_english_names_in_chinese_puppet_text(self):
        zh = read_loc(ZH / "DHGE_v410_global_puppets_l_simp_chinese.yml")
        self.assertEqual([k for k, v in zh.items() if latin_in_chinese(v)], [])
        self.assertEqual(zh["DHGE_v410_univ_rel_PRY"], "扶植也门人民民主共和国")

    def test_generator_carries_the_same_fixes(self):
        src = (ROOT / "tools" / "generate_global_puppets.py").read_text(encoding="utf-8")
        self.assertIn('CN_NAME_FALLBACK: dict[str, str] = {"PRY": "也门人民民主共和国"}', src)
        self.assertIn("CN_NAME_FALLBACK.get(tag, en_nm)", src)
        zh = read_loc(ZH / "DHGE_v410_global_puppets_l_simp_chinese.yml")
        for key in ("DHGE_v410_universal_puppets_cat", "DHGE_v410_universal_puppets_cat_desc",
                    "DHGE_v410_global_puppets_cat_desc", "DHGE_v410_ger_expanded_cat_desc"):
            self.assertIn(f'"{zh[key]}"', src, key)
            self.assertNotRegex(zh[key], r"TAG|兜底|436|换皮|性能")


class LiveMechanics(unittest.TestCase):
    def test_no_doubled_words_in_english(self):
        bad = []
        for p in dhge_files(EN):
            bad += [(p.name, k) for k, v in read_loc(p).items() if doubled_word(v)]
        self.assertEqual(bad, [])

    def test_fixed_state_id_keys_are_clean_in_both_languages(self):
        cases = {
            "DHGE_act2_russia": ("DHGE_act2_amr_harbin_vanguard_desc", "DHGE_act2_amr_vladivostok_yards_desc"),
            "DHGE_dei": ("DHGE_DEI_bastion_of_the_free_kingdom_desc", "DHGE_DEI_palembang_plaju_refineries_desc"),
            "DHGE_act2_engine": ("DHGE_ACT2_CW_CHOKEPOINTS_TEXT",),
        }
        for stem, keys in cases.items():
            zh, en = read_loc(ZH / f"{stem}_l_simp_chinese.yml"), read_loc(EN / f"{stem}_l_english.yml")
            for k in keys:
                self.assertEqual(bracketed_state_ids(zh[k]), [], k)
                self.assertNotRegex(en[k], r"\(\s*\d{2,4}\s*\)", k)

    def test_state_id_debt_stays_down(self):
        import check_mod
        n = len(check_mod._v660_cn_style_items(ROOT / "mod")["cn_style_state_id"])
        self.assertLessEqual(n, 99)

    def test_guide_status_banner_fits(self):
        import test_v660_gui_fit as G
        self.assertEqual(G.fit_report("interface/DHGE_guides_ui.gui", "DHGE_guide_status_banner"), [])

    def test_small_text_fixes(self):
        self.assertIn("统一战线博弈。\\n", read_loc(ZH / "DHGE_prc_civilwar_l_simp_chinese.yml")["DHGE_prc_united_front_cat_desc"])
        self.assertIn("太空竞赛", read_loc(ZH / "DHGE_v340_l_simp_chinese.yml")["DHGE_v340_coldwar_cat_desc"])
        self.assertIn("historical path;\\nother paths", read_loc(EN / "DHGE_phase_b_l_english.yml")["DHGE_GUIDE_BODY_1"])
        self.assertEqual(read_loc(ZH / "DHGE_v370_l_simp_chinese.yml")["DHGE_V370_POL_beck_1"], "延续德波互不侵犯宣言")

    def test_dhge_loc_files_keep_bom_and_parity(self):
        for p in dhge_files(ZH) + dhge_files(EN):
            self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"), p.name)
        for p in dhge_files(ZH):
            twin = EN / p.relative_to(ZH).with_name(p.name.replace("_l_simp_chinese.yml", "_l_english.yml"))
            if not twin.exists():
                continue
            zh, en = read_loc(p), read_loc(twin)
            empty = [k for k, v in zh.items() if not v.strip() and en.get(k, "").strip()]
            self.assertEqual(empty, [], p.name)


if __name__ == "__main__":
    unittest.main()
