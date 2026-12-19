"""Text style guide (lane S, phase 2): a style linter for rewritten DHGE text, plus checks that the guide's
before/after examples point at real keys and that every "after" text obeys the guide.

Guide: docs/反馈/文本风格规范_20261218.md

    python -X utf8 tools/test_v670_S.py                       # run the tests
    python -X utf8 tools/test_v670_S.py --lint FILE.yml --kind 简报 [--prefix DHGE_SW_BRIEF_ ...]
"""

from __future__ import annotations

import argparse
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402

GUIDE = PROJECT_ROOT / "docs" / "反馈" / "文本风格规范_20261218.md"
LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')

# Per-kind limits from the guide, section 二. sent = max chars per sentence, total = (min, max) chars,
# sents = (min, max) sentences, name = max width units (CJK 1, ASCII 0.5), lines = max lines.
KINDS: dict[str, dict] = {
    "介绍": {"sent": 30, "total": (0, 120), "narrative": True, "intro": True},
    "简报": {"line": 30, "total": (0, 120), "lines": 3, "intro": True},
    "国策名": {"name": 10},
    "国策描述": {"sent": 40, "total": (40, 150), "sents": (2, 4), "narrative": True},
    "事件标题": {"name": 12},
    "事件描述": {"sent": 40, "total": (0, 200), "paras": 3, "para_sents": 3, "narrative": True},
    "事件选项": {"name": 12},
    "决议名": {"name": 12},
    "决议描述": {"sent": 40, "total": (0, 80), "sents": (1, 2)},
    "类别描述": {"sent": 40, "total": (0, 80), "sents": (1, 2), "skip_dynamic_lines": True},
    "规则描述": {"sent": 40, "total": (0, 40), "sents": (1, 2)},
    "界面": {"line": 30, "lines": 3},
}

# Guide section 六 B: internal terms the Phase 1 scanner does not cover yet.
GUIDE_JARGON_RE = re.compile(
    r"第[二三四]幕|搭载|挂载|直通|跳线|跳板|兜底|保底|开销|帧率|节流|按需采样|引擎|一键|全量|激活|已就绪|闭环"
    r"|DIY|IF\s*线|DEFCON|TOFA|TAG|超事件\s*#|纯玩家可见|自动对齐|绝不重复|(?<![\d.])[23]\.0(?![\d.])"
)
# Guide section 六 A: counts the Phase 1 count regex misses ("439 国", "26 页", "804 科技", "六大政治主线").
GUIDE_COUNT_RE = re.compile(
    r"\d+\s*(?:国(?![民际会家内旗策])|页|科技|条子分支|条路线|处代理)"
    r"|[一二三四五六七八九十]+大[一-鿿]{0,2}(?:主线|路线|核心|体系)"
)
# Guide section 六 C: never in intro text; elsewhere at most one per text.
SLOGAN_ZERO = (
    "宏大", "波澜壮阔", "史诗级", "全方位", "极致", "硬核", "全新", "震撼", "终极", "重磅", "赋能", "引领", "打造",
    "蓄势待发", "风声鹤唳", "千疮百孔", "十字路口", "命运", "浪潮", "洪流", "熔炉", "格局", "博弈",
)
SLOGAN_RATIONED = ("彻底", "全面", "牢牢", "锻造", "铁腕", "依托", "统筹", "体系")
# Guide section 六 D.
BOILERPLATE_RE = re.compile(r"项下的长远执行根基|屏息凝神|掀起深远回响|奠定坚实基础|新篇章")
LABEL_PREFIX_RE = re.compile(r"^[^：。]{2,20}(?:国策|分支|路线|计划)：")
EN_BANNED_RE = re.compile(
    r"\bv\d+\.\d|\bAct I{1,3}\b|\bTAGs?\b|(?<![\d.])[23]\.0(?![\d.])|\bDIY\b|\bdormant\b|\bfallback\b|frame ?rate"
    r"|zero[- ]overhead|\bforge[sd]?\b|\bunleash|\bepic\b|\bultimate\b|seamless|full closure",
    re.I,
)


def plain(text: str) -> str:
    """Loc value as the player reads it: colour codes, icons, $vars$ and [script calls] removed, \\n as newline."""
    t = text.replace("\\n", "\n")
    t = re.sub(r"§.|£[A-Za-z0-9_\-|]+£?|\$[^$]*\$", "", t)
    return re.sub(r"\[[^\]]*\]", "", t)


def nchars(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def sentences(t: str) -> list[str]:
    return [s for s in re.split(r"[。！？；\n]", t) if s.strip()]


def name_units(s: str) -> float:
    return sum(0.5 if ord(c) < 128 else 1.0 for c in re.sub(r"\s", "", s))


def _scanner_hits(t: str) -> list[str]:
    """The Phase 1 scanner classes (tools/check_mod.py) applied to one text."""
    out = []
    for cls, name in (("version", "_V660_STYLE_VERSION_RE"), ("count", "_V660_STYLE_COUNT_RE"),
                      ("jargon", "_V660_STYLE_JARGON_RE"), ("state_id", "_V660_STYLE_STATE_ID_RE"),
                      ("placeholder", "_V660_STYLE_PLACEHOLDER_RE")):
        rx = getattr(check_mod, name, None)
        if rx is not None and rx.search(t):
            out.append(f"scanner:{cls}")
    if any(w in t for w in getattr(check_mod, "_V660_STYLE_PROMO", ())):
        out.append("scanner:promo")
    return out


def style_violations(text: str, kind: str) -> list[str]:
    """Every guide rule that a Chinese loc value breaks; empty list = passes."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; one of {', '.join(KINDS)}")
    lim = KINDS[kind]
    t = plain(text)
    if lim.get("skip_dynamic_lines"):
        t = "\n".join(line for line in text.replace("\\n", "\n").split("\n") if "[" not in line)
        t = plain(t)
    out = _scanner_hits(t)
    if GUIDE_JARGON_RE.search(t):
        out.append(f"jargon:{GUIDE_JARGON_RE.search(t).group(0)}")
    if GUIDE_COUNT_RE.search(t):
        out.append(f"count:{GUIDE_COUNT_RE.search(t).group(0)}")
    zero = [w for w in SLOGAN_ZERO if w in t]
    if zero:
        out.append(f"slogan:{zero[0]}")
    rationed = sum(t.count(w) for w in SLOGAN_RATIONED)
    if rationed > (0 if lim.get("intro") else 1):
        out.append(f"slogan_rationed:{rationed}")
    if BOILERPLATE_RE.search(t):
        out.append("boilerplate_ending")
    if LABEL_PREFIX_RE.search(t.strip()):
        out.append("label_prefix")
    if re.search(r"[！!]", re.sub(r"“[^”]*”", "", t)):
        out.append("exclamation")
    if lim.get("narrative") and t.rstrip().endswith(("？", "?")):
        out.append("rhetorical_ending")
    if "name" in lim:
        if name_units(t) > lim["name"]:
            out.append(f"name_len:{name_units(t):g}>{lim['name']}")
        if re.search(r"[：:（(]", t):
            out.append("name_subtitle_or_note")
    if "sent" in lim:
        long = [nchars(s) for s in sentences(t) if nchars(s) > lim["sent"]]
        if long:
            out.append(f"sentence_len:{max(long)}>{lim['sent']}")
    if "sents" in lim:
        n = len(sentences(t))
        lo, hi = lim["sents"]
        if not lo <= n <= hi:
            out.append(f"sentence_count:{n} not in {lo}-{hi}")
    if "total" in lim:
        n = nchars(t)
        lo, hi = lim["total"]
        if not lo <= n <= hi:
            out.append(f"total_len:{n} not in {lo}-{hi}")
    if "paras" in lim:
        paras = [p for p in re.split(r"\n\s*\n", t) if p.strip()]
        if len(paras) > lim["paras"]:
            out.append(f"paragraphs:{len(paras)}>{lim['paras']}")
        if any(len(sentences(p)) > lim["para_sents"] for p in paras):
            out.append(f"paragraph_sentences>{lim['para_sents']}")
    if "line" in lim:
        lines = [x for x in t.split("\n") if x.strip()]
        if kind == "简报" and lines and "：" not in lines[0]:
            lines = lines[1:]  # optional header line with the country name
        if any(nchars(x) > lim["line"] for x in lines):
            out.append(f"line_len>{lim['line']}")
        if kind == "简报" and len(lines) != lim["lines"]:
            out.append(f"brief_lines:{len(lines)}!=3")
        if kind != "简报" and len(lines) > lim["lines"]:
            out.append(f"lines:{len(lines)}>{lim['lines']}")
    return out


def english_violations(text: str, kind: str) -> list[str]:
    """Guide section 五 for the English that follows the Chinese."""
    t = plain(text)
    out = []
    m = EN_BANNED_RE.search(t)
    if m:
        out.append(f"en_banned:{m.group(0)}")
    if re.search(r"[一-鿿]", t):
        out.append("en_has_cjk")
    if kind in ("国策名", "决议名", "事件标题", "事件选项"):
        if len(t.strip()) > 30:
            out.append(f"en_name_len:{len(t.strip())}>30")
        return out
    words = [len(s.split()) for s in re.split(r"(?<=[.!?;])\s+|\n", t) if s.strip()]
    if words and max(words) > 25:
        out.append(f"en_sentence_words:{max(words)}>25")
    if KINDS.get(kind, {}).get("intro") and sum(words) > 60:
        out.append(f"en_total_words:{sum(words)}>60")
    return out


EXAMPLE_HEAD_RE = re.compile(r"^### 例 (\d+)｜([^｜]+)｜(.*)$")
EXAMPLE_KEY_RE = re.compile(r"`([A-Za-z0-9_.\-]+)`（`([^`]+?\.yml):(\d+)")


def guide_examples(text: str) -> list[dict]:
    """Parse '### 例 N｜kind｜title' blocks: key, file, line, after (改后) and English (英文)."""
    out: list[dict] = []
    cur: dict | None = None
    for line in text.splitlines():
        m = EXAMPLE_HEAD_RE.match(line)
        if m:
            cur = {"n": int(m.group(1)), "kind": m.group(2), "title": m.group(3)}
            out.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("## "):
            cur = None
            continue
        if line.startswith("- 键："):
            km = EXAMPLE_KEY_RE.search(line)
            if km:
                cur["key"], cur["file"], cur["line"] = km.group(1), km.group(2), int(km.group(3))
            cur["extra_keys"] = re.findall(r"`([A-Za-z0-9_.\-]+)`（同文件 :(\d+)）", line)
        elif line.startswith("- 改后："):
            cur["after"] = line[len("- 改后："):]
        elif line.startswith("- 英文："):
            cur["english"] = line[len("- 英文："):]
    return out


def _loc_keys(path: Path) -> set[str]:
    keys = set()
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        m = LOC_LINE_RE.match(line)
        if m:
            keys.add(m.group(1))
    return keys


class StyleLinterFixtures(unittest.TestCase):
    """One failing and one passing fixture per rule family."""

    def test_intro_with_version_and_counts_fails(self):
        old = "欢迎进入 §Y至暗时刻：破碎黎明 v6.2.0§! —— 439 国 · 804 科技 · 1933–1980 冷战 2.0 与原生 1946、1950 剧本。"
        v = style_violations(old, "介绍")
        self.assertIn("scanner:version", v)
        self.assertTrue(any(x.startswith("count:") for x in v), v)
        self.assertTrue(any(x.startswith("jargon:") for x in v), v)

    def test_intro_news_lead_passes(self):
        self.assertEqual(style_violations("1933年1月。大萧条进入第四年，各国都在找出路。", "介绍"), [])

    def test_intro_rhetorical_ending_and_long_sentence_fail(self):
        v = style_violations("1933年1月1日，十二大核心强国与全球四百多个政权在欧亚与美洲同时站在决定二十世纪走向的路口，哪一道黎明将划破长夜？", "介绍")
        self.assertIn("rhetorical_ending", v)
        self.assertTrue(any(x.startswith("sentence_len:") for x in v), v)

    def test_focus_name_too_long_fails_short_passes(self):
        self.assertTrue(any(x.startswith("name_len:") for x in style_violations("松冈洋右外交狂飙：《德意日三国同盟》与《日苏中立条约》", "国策名")))
        self.assertEqual(style_violations("松冈外交", "国策名"), [])
        self.assertEqual(style_violations("Me 262 喷气机", "国策名"), [])

    def test_focus_desc_state_id_and_slogans_fail(self):
        old = "全面整合泰南宋卡（724）与北大年丰饶胶锡产区后，铁腕元帅宣布大泰国已彻底摆脱缓冲国宿命。昂首自立为区域霸主。"
        v = style_violations(old, "国策描述")
        self.assertIn("scanner:state_id", v)
        self.assertTrue(any(x.startswith("slogan_rationed:") for x in v), v)

    def test_focus_desc_label_prefix_and_boilerplate_fail(self):
        self.assertIn("label_prefix", style_violations("四大国统一大修国策：华尔街密谋档案。", "国策描述"))
        self.assertIn("boilerplate_ending", style_violations("各省代表起草宪法草案，进一步夯实中华各省「召开国民制宪大会」项下的长远执行根基。", "国策描述"))

    def test_event_exclamation_outside_quote_fails_inside_passes(self):
        self.assertIn("exclamation", style_violations("1933年2月27日夜，国会大厦起火！警方在现场抓到一名荷兰青年。", "事件描述"))
        self.assertNotIn("exclamation", style_violations("1933年2月27日夜，国会大厦起火。戈林在现场喊道：“这是共产党干的！”", "事件描述"))

    def test_brief_needs_three_short_lines(self):
        good = "§G处境§!：本国没有单独的开局简报。\\n§Y方向§!：可走的路线写在路线指南的本国页面。\\n§C第一步§!：点击右上角「? 指南」。"
        self.assertEqual(style_violations(good, "简报"), [])
        bad = "§G处境§!：凡尔赛条约、魏玛危机与国防军拉锯并存，可借帝国财政议事台平衡梅福券债务与扩军节奏。\\n§Y方向§!：沿历史推进。"
        v = style_violations(bad, "简报")
        self.assertTrue(any(x.startswith("line_len") for x in v), v)
        self.assertTrue(any(x.startswith("brief_lines") for x in v), v)

    def test_category_desc_dynamic_lines_not_counted(self):
        text = "占领他国首府后，可在此扶植该国政府为附庸。每次释放都要花费政治点数。\\n[ROOT.DHGE_GetPuppetSummary]"
        self.assertEqual(style_violations(text, "类别描述"), [])
        self.assertTrue(any(x.startswith("jargon:") for x in style_violations("零 AI 性能开销通用兜底面板。", "类别描述")))

    def test_english_banned_and_long_fail(self):
        self.assertTrue(english_violations("Welcome to v6.2.0 — 439 TAGs, Cold War 2.0 and Act II.", "介绍"))
        self.assertEqual(english_violations("January 1933. The Depression is in its fourth year.", "介绍"), [])
        self.assertTrue(english_violations("Matsuoka Diplomacy: Tripartite & Soviet Neutrality Pacts", "国策名"))

    def test_unknown_kind_raises(self):
        with self.assertRaises(ValueError):
            style_violations("文本", "不存在的类型")


@unittest.skipUnless(GUIDE.is_file(), "style guide docs/反馈/文本风格规范_20261218.md is not in this checkout")
class StyleGuideLiveTree(unittest.TestCase):
    """The guide cites real bilingual keys, and its own 'after' texts obey it."""

    @classmethod
    def setUpClass(cls):
        cls.text = GUIDE.read_text(encoding="utf-8")
        cls.examples = guide_examples(cls.text)

    def test_guide_covers_every_topic(self):
        for topic in ("介绍性文本", "新闻导语", "固定三行", "国策名", "国策描述", "事件", "决议名", "决议类别描述",
                      "英文怎么跟中文", "禁用词和替换", "改前 / 改后示例", "历史准确性"):
            self.assertIn(topic, self.text, topic)

    def test_at_least_ten_examples_with_after_and_english(self):
        self.assertGreaterEqual(len(self.examples), 10)
        for ex in self.examples:
            with self.subTest(n=ex["n"]):
                self.assertIn(ex["kind"], KINDS)
                for field in ("key", "file", "line", "after", "english"):
                    self.assertIn(field, ex)

    def test_examples_cite_real_keys_in_both_languages(self):
        for ex in self.examples:
            with self.subTest(n=ex["n"], key=ex.get("key")):
                cn = PROJECT_ROOT / ex["file"]
                self.assertTrue(cn.is_file(), cn)
                self.assertIn(ex["key"], _loc_keys(cn))
                en = cn.parent.parent / "english" / cn.name.replace("_l_simp_chinese.yml", "_l_english.yml")
                self.assertTrue(en.is_file(), en)
                self.assertIn(ex["key"], _loc_keys(en))
                lines = cn.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                self.assertLessEqual(ex["line"], len(lines) + 1)
                for extra, _ln in ex.get("extra_keys", []):
                    self.assertIn(extra, _loc_keys(cn))

    def test_after_texts_obey_the_guide(self):
        for ex in self.examples:
            with self.subTest(n=ex["n"], key=ex.get("key")):
                self.assertEqual(style_violations(ex["after"], ex["kind"]), [])
                self.assertEqual(english_violations(ex["english"], ex["kind"]), [])

    def test_guide_has_no_forbidden_public_words(self):
        for pat, label in check_mod.FORBIDDEN_PATTERNS:
            if label in ("Claude", "Gemini", "Codex"):
                self.assertIsNone(pat.search(self.text), label)
        self.assertIsNone(re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b)", self.text, re.I))


def _lint(path: Path, kind: str, prefixes: list[str]) -> int:
    bad = 0
    for i, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
        m = LOC_LINE_RE.match(line)
        if not m or (prefixes and not m.group(1).startswith(tuple(prefixes))):
            continue
        is_en = "_l_english" in path.name
        v = english_violations(m.group(2), kind) if is_en else style_violations(m.group(2), kind)
        if v:
            bad += 1
            print(f"{path.name}:{i}: {m.group(1)}: {'; '.join(v)}")
    print(f"{bad} key(s) with violations")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--lint" in sys.argv:
        ap = argparse.ArgumentParser(description="Lint loc keys against docs/反馈/文本风格规范_20261218.md")
        ap.add_argument("--lint", required=True, type=Path)
        ap.add_argument("--kind", required=True, choices=list(KINDS))
        ap.add_argument("--prefix", nargs="*", default=[])
        a = ap.parse_args()
        raise SystemExit(_lint(a.lint, a.kind, a.prefix))
    unittest.main()
