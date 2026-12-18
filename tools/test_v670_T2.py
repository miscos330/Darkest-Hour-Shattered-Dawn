"""Phase 2 lane T2 (plan 2.3 + the English-remnant half of 2.4): mechanical cleanup of event, decision and
idea text. Scanners with one failing and one passing fixture each, plus live-tree assertions on the files
this lane rewrote.

    python -X utf8 tools/test_v670_T2.py
"""

from __future__ import annotations

import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
import generate_global_puppets as puppets  # noqa: E402

LOC = PROJECT_ROOT / "mod" / "localisation"
ZH = LOC / "simp_chinese"
EN = LOC / "english"
# HOI4 reads a value up to the last quote on the line, so inner quotes are part of the value.
LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"(.*)"[ \t]*(?:#[^"]*)?$')

T2_JARGON_RE = re.compile(r"第[二三四]幕|\bAct ?(?:I{1,3}|IV)\b|大修|精修|搭载|\bTAG\b|休眠|兜底|[Dd]ormant tag")
STATE_FORMS_RE = re.compile(
    r"[（(]\s*(?:[Ss]tates?\s*|州\s*|地区\s*|地块\s*)?#?\s*\d{1,4}(?:\s*(?:/|、|,|，|->|→)\s*\d{1,4})*\s*(?:号州|州)?\s*[)）]"
    r"|首府地块|主锚点地块|\b[Ss]tate\s+\d{1,4}\b"
)
# NDH and ROC are part of real historical names ("Independent State of Croatia (NDH)"), not tag codes.
TAG_CODE_RE = re.compile(r"[（(]\s*(?!NDH|ROC)[A-Z][A-Z0-9]{2}\s*[)）]|\[[A-Z][A-Z0-9]{2}\](?!\.)")
CJK_RE = re.compile(r"[一-鿿]")
LATIN_RE = re.compile(r"[A-Za-z]")


def read_loc(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = LOC_RE.match(line)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def strip_scripted(text: str) -> str:
    return re.sub(r"\[[^\]]*\]|\$[^$]*\$|£[^£\s]*£?", "", text)


def state_id_hits(text: str) -> list[str]:
    """State-ID forms that must not reach players: (724), (State 145), （145州）, (523/1604), 首府地块."""
    return [m.group(0) for m in STATE_FORMS_RE.finditer(strip_scripted(text)) if not re.search(r"19\d\d|20\d\d", m.group(0))]


def jargon_hits(text: str) -> list[str]:
    return T2_JARGON_RE.findall(text)


def is_english_remnant(text: str) -> bool:
    """A Chinese-file value that is still plain English (check_mod's english class: <2 CJK, >40 Latin)."""
    body = re.sub(r"§.|\\n", " ", strip_scripted(text))
    return len(CJK_RE.findall(body)) < 2 and len(LATIN_RE.findall(body)) > 40


def shared_fragments(values: dict[str, str], n: int = 14, min_keys: int = 5) -> dict[str, set[str]]:
    """CJK runs of n characters that appear in min_keys or more keys (the guide's boilerplate rule)."""
    seen: dict[str, set[str]] = defaultdict(set)
    for key, val in values.items():
        for run in re.findall(r"[一-鿿，、；：“”「」]{%d,}" % n, strip_scripted(val)):
            for i in range(len(run) - n + 1):
                seen[run[i:i + n]].add(key)
    return {frag: keys for frag, keys in seen.items() if len(keys) >= min_keys}


def has_inner_quote(value: str) -> bool:
    return '"' in value.replace('\\"', "")


class StateIdScannerTest(unittest.TestCase):
    def test_flags_bracketed_and_listed_ids(self):
        for bad in ("宋卡（724）", "Palembang (672) oilfields", "奥兰群岛（145州）", "Aland (State 145)",
                    "空投补给（523/1604）", "（432→325）", "（主锚点地块 109）", "control Berlin (State 1057).",
                    "factories to state 368"):
            self.assertTrue(state_id_hits(bad), bad)

    def test_passes_plain_text_and_years(self):
        for good in ("宋卡", "Palembang oilfields", "1939年3月22日：柏林强索梅梅尔（克莱佩达）", "Fall Gelb (1940)",
                     "[724.GetName]", "KV-1 heavy tank"):
            self.assertEqual(state_id_hits(good), [], good)


class JargonScannerTest(unittest.TestCase):
    def test_flags_internal_words(self):
        for bad in ("迈入第二幕生死大考", "Act II: Execution Friction", "休眠 TAG：战时占领首府即可立即释放", "Dormant tag: releasable"):
            self.assertTrue(jargon_hits(bad), bad)

    def test_passes_plain_words(self):
        for good in ("高举红旗，迎接生死大考！", "Execution Friction", "无线电遥测信号完整", "Overhaul the corps"):
            self.assertEqual(jargon_hits(good), [], good)


class ReleaseTextTemplateTest(unittest.TestCase):
    def test_old_template_fails_the_checks(self):
        old = "由 [GER.GetNameDef] 扶植建立：北高加索-达吉斯坦山地保护区（首府地块 1351 - Dagestan）。（休眠 TAG：战时占领首府即可立即释放。）"
        self.assertTrue(jargon_hits(old))
        self.assertTrue(state_id_hits(old))

    def test_generator_template_is_plain(self):
        for kind in ("universal", "bespoke", "bespoke_sov"):
            texts = puppets.release_texts(kind, "Dagestan", "达吉斯坦", "Dagestan", "达吉斯坦",
                                          puppets.TIER_TT_EN["regional"] if hasattr(puppets, "TIER_TT_EN") else "3 security units",
                                          puppets.TIER_TT_CN["regional"], overlord="GER")
            for field, (en, cn) in texts.items():
                for text in (en, cn):
                    self.assertEqual(jargon_hits(text), [], (kind, field, text))
                    self.assertEqual(state_id_hits(text), [], (kind, field, text))
                    self.assertIsNone(TAG_CODE_RE.search(text), (kind, field, text))
                self.assertGreaterEqual(len(CJK_RE.findall(cn)), 4, (kind, field))


class EnglishRemnantScannerTest(unittest.TestCase):
    def test_flags_untranslated_line(self):
        self.assertTrue(is_english_remnant("Following the February 1936 elections, President Niceto Alcalá-Zamora now finds himself cornered."))

    def test_passes_translated_line_and_short_codes(self):
        self.assertFalse(is_english_remnant("1936年2月大选后，总统尼塞托·阿尔卡拉-萨莫拉陷入困境。"))
        self.assertFalse(is_english_remnant("§YPZL.23§!"))
        self.assertFalse(is_english_remnant("$MODIFIER_ARMY_ARMOR_ATTACK_FACTOR$: [?GER_x|+=2%] 防空装备"))


class SharedFragmentScannerTest(unittest.TestCase):
    def test_flags_sentence_shared_by_five_keys(self):
        filler = "参谋总部与内阁各司正紧盯每一项前线与财政指标"
        vals = {f"k{i}": f"第{i}号事件开场。{filler}。" for i in range(5)}
        self.assertTrue(shared_fragments(vals))

    def test_passes_distinct_sentences(self):
        vals = {"a": "「东方会技术官僚维新」方案提交内阁，争论激烈。", "b": "「西伯利亚寒带铁道攻势」推行九周，阻力集中出现。",
                "c": "「欧洲煤钢联营蓝图」初见成效，首批报告已送到。", "d": "「法国情报二处」写入国家体制。",
                "e": "我军已控制摩加迪沙及非洲之角沿岸，索马里的战后安排须尽快决定。"}
        self.assertEqual(shared_fragments(vals), {})


class InnerQuoteScannerTest(unittest.TestCase):
    def test_flags_unescaped_inner_quote(self):
        self.assertTrue(has_inner_quote('Two weeks into "Total War", resistance surfaces.'))

    def test_passes_escaped_or_cjk_quotes(self):
        self.assertFalse(has_inner_quote('Two weeks into Total War, resistance surfaces.'))
        self.assertFalse(has_inner_quote('a \\"quoted\\" word'))
        self.assertFalse(has_inner_quote("「总体战」推行两周"))


def is_event_or_decision_key(key: str) -> bool:
    return bool(re.search(r"\.\d+\.[a-z]+$|\.\d+\.[A-Z]$|_rel_|^DHGE_annex", key))


class LiveTreeTest(unittest.TestCase):
    REWRITTEN = ("DHGE_v3_core", "DHGE_v3_west", "DHGE_v3_med", "DHGE_v220_annex", "DHGE_v401", "DHGE_v410_global_puppets",
                 "DHGE_usa_v13", "DHGE_jap_v13", "DHGE_fra_v12", "DHGE_finland", "DHGE_naj", "DHGE_prc_civilwar",
                 "DHGE_phi", "DHGE_vin", "DHGE_raj", "DHGE_saf", "DHGE_ast", "DHGE_can", "DHGE_v300_ach_se80")

    def files(self, stem: str) -> tuple[Path, Path]:
        return ZH / f"{stem}_l_simp_chinese.yml", EN / f"{stem}_l_english.yml"

    def test_no_state_ids_in_rewritten_event_and_decision_keys(self):
        bad = []
        for stem in self.REWRITTEN:
            for path in self.files(stem):
                for key, val in read_loc(path).items():
                    if is_event_or_decision_key(key):
                        bad += [(path.name, key, hit) for hit in state_id_hits(val)]
        self.assertEqual(bad, [])

    def test_release_decisions_have_no_tag_or_dormant_wording(self):
        bad = []
        for stem in ("DHGE_v401", "DHGE_v410_global_puppets"):
            for path in self.files(stem):
                for key, val in read_loc(path).items():
                    if "_rel_" not in key:
                        continue
                    if jargon_hits(val) or state_id_hits(val) or TAG_CODE_RE.search(strip_scripted(val)):
                        bad.append((path.name, key, val[:80]))
        self.assertEqual(bad, [])
        self.assertGreater(len(read_loc(ZH / "DHGE_v410_global_puppets_l_simp_chinese.yml")), 3000)

    def test_v3_core_chain_options_use_short_labels(self):
        """The 92 policy chains share one option set; the old long template options must be gone."""
        opts = {k: v for k, v in read_loc(ZH / "DHGE_v3_core_l_simp_chinese.yml").items() if re.search(r"^DHGE_v3_core\.\d+\.[a-c]$", k)}
        old = [k for k, v in opts.items() if re.search(r"甘冒一时动荡|兼顾各方利益审慎折冲|承受短期震荡|以稳固大局为首要前提", v)]
        self.assertEqual(old, [])
        self.assertGreaterEqual(sum(1 for v in opts.values() if v in ("派督查团强推", "借机裁撤冗员", "发津贴安抚基层")), 92 * 3)

    def test_v3_west_titles_have_no_act_markers(self):
        en = {k: v for k, v in read_loc(EN / "DHGE_v3_west_l_english.yml").items() if k.endswith(".t")}
        zh = {k: v for k, v in read_loc(ZH / "DHGE_v3_west_l_simp_chinese.yml").items() if k.endswith(".t")}
        self.assertEqual([k for k, v in en.items() if re.search(r"\bAct (?:I{1,3}|IV)\b", v)], [])
        self.assertEqual([k for k, v in zh.items() if re.search(r"序幕：|深化：|转折：|终章：", v)], [])

    def test_no_inner_quotes_in_rewritten_english(self):
        bad = []
        for stem in ("DHGE_v3_core", "DHGE_v3_west", "DHGE_v220_annex"):
            bad += [(stem, k) for k, v in read_loc(EN / f"{stem}_l_english.yml").items() if has_inner_quote(v)]
        self.assertEqual(bad, [])

    def test_annex_paragraph_rewritten(self):
        zh = {k: v for k, v in read_loc(ZH / "DHGE_v220_annex_l_simp_chinese.yml").items() if re.match(r"DHGE_annex_\w+\.\d+\.d$", k)}
        self.assertGreaterEqual(len(zh), 100)
        self.assertEqual([k for k, v in zh.items() if "强吞占领抵抗" in v or "外交部与最高统帅部" in v], [])
        self.assertEqual([k for k, v in zh.items() if "顺从度满80%" not in v], [])

    def test_v3_core_event_text_has_no_shared_filler(self):
        vals = {k: v for k, v in read_loc(ZH / "DHGE_v3_core_l_simp_chinese.yml").items() if re.search(r"\.\d+\.d$", k)}
        self.assertNotIn("参谋总部与内阁各司正紧盯每一项前线与财政指标", "".join(vals.values()))

    def test_translated_english_remnants_are_chinese_now(self):
        sample = {
            "SPA_l_simp_chinese.yml": ("SPA_PreWar.9.d", "SPN_Civil_War_Politics.2.d", "SPA_Fortify_Madrid_desc"),
            "POL_l_simp_chinese.yml": ("POL_Navy.8.d", "POL_Cipher_Bureau", "POL_The_Internal_Defense_Germans_desc"),
            "ETH_l_simp_chinese.yml": ("ETH_Exile.1.d", "ETH_Flight_Schools_idea_desc"),
            "SAU_l_simp_chinese.yml": ("SAU_YEM_War.1.d", "SAU_YEM_War.3.A"),
            "_UN_l_simp_chinese.yml": ("UN_WAR_EXHAUSTION_EXPLANATION_TT",),
            "_War_Room_Operations_l_simp_chinese.yml": ("GER_Ruestungsprogramm_B_desc", "GER_Aufbau_Ost_2_TT"),
            "GER_l_simp_chinese.yml": ("GER_Reichsparteitag.8.d",),
            "FIN_l_simp_chinese.yml": ("FIN_Moscow_Armistice.1.d",),
            "DHGE_v500_base_loc_parity_l_simp_chinese.yml": ("UN_War_Exhaustion.8.A.d",),
        }
        bad = []
        for fname, keys in sample.items():
            vals = read_loc(ZH / fname)
            bad += [(fname, k) for k in keys if k not in vals or is_english_remnant(vals[k])]
        self.assertEqual(bad, [])

    def test_check_mod_english_class_is_empty(self):
        items = check_mod._v660_cn_style_items(PROJECT_ROOT / "mod")
        self.assertEqual(sorted(items["cn_style_english"]), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
