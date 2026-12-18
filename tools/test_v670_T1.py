#!/usr/bin/env python3
"""Lane T1 (plan 2.1 + 2.2): first-screen text, route guide, category / rule / tooltip text.

Fixture tests prove each scanner fails a bad text and passes a good one; live-tree tests pin
the rewritten loc so a later edit cannot bring back versions, counts, state IDs, the old
three-line briefing breakage or the 1965 Canadian flag.

Run: python -X utf8 tools/test_v670_T1.py
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
LOC = MOD / "localisation"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
import test_v670_S as S  # noqa: E402

# Prefixes the Phase 1 scanner treats as first-screen text, plus the other T1-owned families.
FIRST_SCREEN_RE = re.compile(
    r"^(DHGE_SW_|DHGE_DASH_WIZARD|DHGE_BOOKMARK_|DHGE_BM_|DHGE_BM46|DHGE_BM50|DHGE_OTHER_EXPANDED"
    r"|DHGE_GUIDE|DHGE_ROUTE_|DHGE_INTRO_BADGE|DHGE_PSS_)"
)
OWNED_RE = re.compile(
    FIRST_SCREEN_RE.pattern[:-1]
    + r"|DHGE_LOADING_TIP_|DHGE_v400_tt_DHGE_guide|BOOKMARK_19(33|46|50)_|STARTDATE_1933_desc$|FE_COUNTRY_SUBTITLE$"
    r"|DHGE_TBD_|DHGE_TB_DRAWER_BTN_TT$|DHGE_DASH_GUIDES_TT$)"
)
BRIEF_RE = re.compile(r"^DHGE_SW_.*BRIEF_(?!HEADER)")
CARD_RE = re.compile(r"^(DHGE_BM_[A-Z]+_DESC|DHGE_BM46_[A-Z]+_DESC|DHGE_BM50_[A-Z_]+_DESC|DHGE_OTHER_EXPANDED_DESC|BOOKMARK_19(33|46|50)_DESC)$")
ROUTE_RE = re.compile(r"^DHGE_ROUTE_([A-Z]{3})_(\d)$")
PUBLIC_BANNED_RE = re.compile(r"作者|原作者|贡献者|\bauthor\b|\bcontributor\b|Claude|\bTNO\b|\bKR\b|\bKX\b|人工智能", re.I)
STATE_ID_RE = re.compile(r"[（(]\s*(州|State)?#?\d{2,4}(/\d{2,4})?[)）]")
NUMERIC_COUNT_RE = re.compile(r"\d+\s*(?:张|项|款|国(?![库民际会家内旗策共])|页|套|个国家|大核心)")
VERSION_RE = re.compile(r"\bv\d+(\.\d+)+|（v\d|\(v\d")


def load(lang: str) -> dict[str, tuple[str, str, int]]:
    out: dict[str, tuple[str, str, int]] = {}
    for fp in sorted((LOC / lang).rglob("*.yml")):
        for i, line in enumerate(fp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            m = S.LOC_LINE_RE.match(line)
            if m:
                out[m.group(1)] = (m.group(2), fp.name, i)
    return out


def public_text_problems(text: str) -> list[str]:
    """Versions, feature counts, state IDs and banned public words in one loc value."""
    t = S.plain(text)
    out = []
    if VERSION_RE.search(text):
        out.append("version")
    counts = [m for rx in (NUMERIC_COUNT_RE, S.GUIDE_COUNT_RE) for m in rx.finditer(t) if t[m.end():m.end() + 1] != "库"]
    if counts:
        out.append(f"count:{counts[0].group(0)}")
    if any(not 1700 <= int(re.search(r"\d+", m.group(0)).group(0)) <= 1990 for m in STATE_ID_RE.finditer(t)):
        out.append("state_id")  # （1700）-（1990） reads as a year in quotes, so lone state IDs in that range are not caught
    m = PUBLIC_BANNED_RE.search(t)
    if m:
        out.append(f"banned:{m.group(0)}")
    return out


def brief_problems(text: str) -> list[str]:
    """Three-line briefing: optional title, then 处境 / 方向 / 第一步 in that order."""
    out = S.style_violations(text, "简报")
    labels = re.findall(r"§[A-Z](处境|方向|第一步)§!：", text)
    if labels != ["处境", "方向", "第一步"]:
        out.append(f"labels:{labels}")
    return out


def route_page_problems(key: str, text: str) -> list[str]:
    m = ROUTE_RE.match(key)
    if not m:
        return ["not_a_route_key"]
    tag, n = m.groups()
    out = [v for v in S.style_violations(text, "界面") if not v.startswith(("line_len", "lines:"))]
    if "【前三步】" not in text:
        out.append("no_first_steps")
    if "【关键风险】" not in text and "【提示】" not in text:
        out.append("no_risk_or_tip")
    steps = re.findall(rf"\[{tag}\.DHGE_Step_{tag}_{n}_(\d)\]", text)
    if steps != ["1", "2", "3"]:
        out.append(f"step_markers:{steps}")
    if re.search(r"超事件\s*#|#\d{2}", text):
        out.append("event_number")
    if re.search(r"第[一二三四]幕", text):
        out.append("act_label")
    if STATE_ID_RE.search(S.plain(text)):
        out.append("state_id")
    return out


def category_pictures(text: str) -> list[str]:
    return re.findall(r"^\s*picture\s*=\s*(\S+)", text, re.M)


class T1ScannerFixtures(unittest.TestCase):
    def test_public_text_fails(self):
        for bad in ("打开 26 页全球路线指南", "动态架空重玩导演引擎（v6.0）", "加固达尔文（520）", "莫尔兹比港（523/1604）", "本模组作者整理", "收录 144 张超级事件"):
            self.assertTrue(public_text_problems(bad), bad)

    def test_public_text_passes(self):
        for good in ("打开路线指南，查看各国路线。", "投入 45 国库资金", "1946年1月1日的世界", "——俾斯麦（1862）"):
            self.assertEqual(public_text_problems(good), [], good)

    def test_brief_fails(self):
        self.assertTrue(brief_problems(r"§Y德国§!\n柏林正站在历史的十字路口，一切都取决于你的选择。"))
        self.assertTrue(brief_problems(r"§G方向§!：先走这里\n§G处境§!：很乱\n§C第一步§!：点按钮"))

    def test_brief_passes(self):
        ok = r"§Y德国§!\n§G处境§!：国会大厦刚刚起火。\n§Y方向§!：守住议会，或者夺权。\n§C第一步§!：打开决议栏的危机类别。"
        self.assertEqual(brief_problems(ok), [])

    def test_route_page_fails(self):
        bad = r"§Y路线 1：第一幕 褐衫§!\n[GER.DHGE_Step_GER_1_1] 触发超事件 #01\n控制柏林（64）"
        probs = route_page_problems("DHGE_ROUTE_GER_1", bad)
        for p in ("no_first_steps", "event_number", "act_label", "state_id"):
            self.assertIn(p, probs)

    def test_route_page_passes(self):
        ok = (r"§Y路线 1：褐衫革命§!\n§G【前三步】§!\n[GER.DHGE_Step_GER_1_1]  完成国策\n"
              r"[GER.DHGE_Step_GER_1_2]  支持冲锋队\n[GER.DHGE_Step_GER_1_3]  触发超级事件「褐衫革命」\n§R【关键风险】§!别拖延。")
        self.assertEqual(route_page_problems("DHGE_ROUTE_GER_1", ok), [])

    def test_category_picture_parser(self):
        self.assertEqual(category_pictures("a = {\n\tpicture = GFX_DHGE_hdr_can\n}"), ["GFX_DHGE_hdr_can"])
        self.assertEqual(category_pictures("a = {\n\ticon = GFX_x\n}"), [])


class T1LiveTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cn = load("simp_chinese")
        cls.en = load("english")

    def _keys(self, rx):
        return [k for k in self.cn if rx.search(k)]

    def test_first_screen_class_is_zero(self):
        items = check_mod._v660_cn_style_items(MOD)
        self.assertEqual(sorted(items["cn_style_first_screen"]), [])

    def test_owned_text_has_no_version_count_or_state_id(self):
        bad = {}
        for k in self._keys(OWNED_RE):
            p = public_text_problems(self.cn[k][0])
            if k in self.en:
                p += [f"en:{x}" for x in public_text_problems(self.en[k][0]) if x in ("version", "state_id") or x.startswith("banned")]
            if p:
                bad[k] = p
        self.assertEqual(bad, {})

    def test_owned_keys_have_english(self):
        missing = [k for k in self._keys(OWNED_RE) if k not in self.en]
        self.assertEqual(missing, [])

    def test_briefs(self):
        keys = self._keys(BRIEF_RE)
        self.assertGreaterEqual(len(keys), 30)
        bad = {k: brief_problems(self.cn[k][0]) for k in keys if brief_problems(self.cn[k][0])}
        self.assertEqual(bad, {})
        bad_en = {k: S.english_violations(self.en[k][0], "简报") for k in keys if S.english_violations(self.en[k][0], "简报")}
        self.assertEqual(bad_en, {})
        uneven = [k for k in keys if self.cn[k][0].count("\\n") != self.en[k][0].count("\\n")]
        self.assertEqual(uneven, [], "Chinese and English briefs must have the same lines")

    def test_bookmark_cards(self):
        keys = self._keys(CARD_RE)
        self.assertGreaterEqual(len(keys), 40)
        bad = {k: S.style_violations(self.cn[k][0], "介绍") for k in keys if S.style_violations(self.cn[k][0], "介绍")}
        self.assertEqual(bad, {})
        bad_en = {k: S.english_violations(self.en[k][0], "介绍") for k in keys if S.english_violations(self.en[k][0], "介绍")}
        self.assertEqual(bad_en, {})

    def test_route_pages(self):
        keys = self._keys(ROUTE_RE)
        self.assertEqual(len(keys), 72)
        bad = {k: route_page_problems(k, self.cn[k][0]) for k in keys if route_page_problems(k, self.cn[k][0])}
        self.assertEqual(bad, {})
        for k in keys:
            self.assertIn("[First steps]", self.en[k][0], k)
            self.assertNotRegex(self.en[k][0], r"\bAct I", k)

    def test_guide_pages_have_three_sections(self):
        for i in range(1, 27):
            for lang, labels in ((self.cn, ("【怎么进入】", "【前三步】")), (self.en, ("[How to enter]", "[First steps]"))):
                body = lang[f"DHGE_GUIDE_BODY_{i}"][0]
                for lab in labels:
                    self.assertIn(lab, body, f"DHGE_GUIDE_BODY_{i}")

    def test_historical_fixes(self):
        self.assertNotIn("十七度线", self.cn["DHGE_BM46_VIN_DESC"][0])
        self.assertNotIn("17th", self.en["DHGE_BM46_VIN_DESC"][0])
        self.assertIn("重庆", self.cn["DHGE_BM46_CHI_DESC"][0])
        self.assertIn("Chongqing", self.en["DHGE_BM46_CHI_DESC"][0])
        for k in self._keys(OWNED_RE) + ["DHGE_BUTTERFLY_SCHLEICHER_QUERFRONT"]:
            if k in self.cn:
                self.assertNotIn("施莱西尔", self.cn[k][0], k)

    def test_jumpstart_rules_note_the_calendar_once_each(self):
        for k in ("DHGE_ACT2_SCENARIO_DIRECT_TRIPOLAR_DESC", "DHGE_ACT2_SCENARIO_DIRECT_BIPOLAR_DESC",
                  "DHGE_ACT2_SCENARIO_DIRECT_YALTA_1946_DESC", "DHGE_ACT2_SCENARIO_DIRECT_MULTIPOLAR_ALT_DESC"):
            self.assertEqual(self.cn[k][0].count("顶栏日期仍显示1933年"), 1, k)
            self.assertEqual(S.style_violations(self.cn[k][0], "规则描述"), [], k)

    def test_menu_version_is_kept(self):
        self.assertIn("DHGE_MENU_VERSION", self.cn)

    def test_canada_header_is_not_the_1965_flag(self):
        cats = MOD / "common" / "decisions" / "categories"
        users = [p.name for p in cats.glob("*.txt") if "GFX_DHGE_hdr_can" in category_pictures(p.read_text(encoding="utf-8-sig", errors="replace"))]
        self.assertEqual(users, [])
        gfx = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "interface").glob("*.gfx"))
        for p in ("DHGE_can_categories.txt", "DHGE_can_v13_cat.txt"):
            for pic in category_pictures((cats / p).read_text(encoding="utf-8-sig")):
                self.assertRegex(gfx, rf'name\s*=\s*"{pic}"', pic)

    def test_finale_generator_matches_hand_edits(self):
        """build_v600_finale.py does not reproduce its yml byte-for-byte; its strings must at least match."""
        src = (SCRIPT_DIR / "build_v600_finale.py").read_text(encoding="utf-8")
        for k in ("DHGE_GUIDE_BODY_23", "DHGE_GUIDE_HDR_26", "DHGE_RULE_REPLAY_DIRECTOR", "DHGE_DIRECTOR_CHAOS_DESC",
                  "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE"):
            for lang in (self.cn, self.en):
                v = lang[k][0].replace('\\"', "'")
                self.assertIn(v.replace("\\", "\\\\"), src, k)
        self.assertNotRegex(src, r"（v6\.0）|\(v6\.0\)\"")


if __name__ == "__main__":
    unittest.main()
