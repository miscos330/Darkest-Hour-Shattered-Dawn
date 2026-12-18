"""Lane T3 (phase 2, plan items 2.4 and 2.7): focus descriptions and focus names.

- Placeholder focus descriptions ("<label>国策：<title>") are replaced by period text everywhere outside the
  route trees that other lanes own (German alt-expansion, SOV white, POL, ETH).
- No focus name wraps to three lines (over 294 px) or sits over the 220 px soft limit (hoi_16mbs).
- The hand-written v340-v370 focus texts follow the style guide (docs/反馈/文本风格规范_20261218.md).

    python -X utf8 tools/test_v670_T3.py
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
import test_v670_S as style  # noqa: E402

MOD = PROJECT_ROOT / "mod"
CN_DIR = MOD / "localisation" / "simp_chinese"
EN_DIR = MOD / "localisation" / "english"
LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')

# The audit's placeholder pattern: a short label ending in 国策/分支/路线/计划, a full-width colon, then the title.
PLACEHOLDER_RE = re.compile(r"^[^：]{2,20}(国策|分支|路线|计划)：")

# Route trees whose descriptions belong to the route lanes; their placeholders are left for those lanes.
ROUTE_LANE_PREFIXES = ("DHGE_GER_ALT_", "DHGE_V360_SOV_W_", "DHGE_V370_POL_", "DHGE_V370_ETH_")
ROUTE_LANE_PLACEHOLDERS_MAX = 84

# Focus families whose descriptions this lane wrote by hand (v340-v370 expansions).
REWRITTEN_PREFIXES = ("DHGE_YEXP_", "DHGE_GER_v35_", "DHGE_V360_", "DHGE_V370_", "DHGE_N4A_")
REWRITTEN_FILES = ("DHGE_v340", "DHGE_v350", "DHGE_v360", "DHGE_v370")


def is_placeholder(desc: str) -> bool:
    return bool(PLACEHOLDER_RE.match(desc))


def load_loc(folder: Path) -> dict[str, tuple[str, str]]:
    """key -> (file name, value) over the DHGE loc files of one language."""
    out: dict[str, tuple[str, str]] = {}
    for fp in sorted(folder.glob("DHGE*.yml")):
        for line in fp.read_text(encoding="utf-8-sig").splitlines():
            m = LOC_LINE_RE.match(line)
            if m:
                out[m.group(1)] = (fp.name, m.group(2))
    return out


def focus_ids() -> set[str]:
    idx = check_mod._V660Index(MOD)
    ids: set[str] = set()
    for fp in sorted((MOD / "common" / "national_focus").glob("*.txt")):
        for n in check_mod.walk_nodes(idx.parse(fp)):
            if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                fid = check_mod.first_scalar(n.value, "id")
                if fid:
                    ids.add(fid)
    return ids


def font() -> check_mod._V660Font:
    return check_mod._V660Font([MOD], "hoi_16mbs")


class PlaceholderScannerTest(unittest.TestCase):
    def test_label_title_pattern_is_flagged(self):
        self.assertTrue(is_placeholder("第二幕冷战深化国策：成立航空航天局"))
        self.assertTrue(is_placeholder("1933年英国路线：国王拒绝退位"))

    def test_period_text_passes(self):
        self.assertFalse(is_placeholder("1958年7月，艾森豪威尔签署《国家航空航天法》。民用航天从此与军方分开。"))
        # A colon later in a sentence is not the label pattern.
        self.assertFalse(is_placeholder("这一年，国务院下令：全国统一度量衡。各省限期完成。"))


class NameWidthTest(unittest.TestCase):
    def test_ten_cjk_characters_fit_one_line(self):
        f = font()
        self.assertLessEqual(f.width("光复莫斯科与里加之战"), 2 * 110)
        self.assertEqual(f.width("中" * 10), 10 * f.cjk)

    def test_long_compound_name_overflows(self):
        f = font()
        long_name = "粉碎东方防线：光复明斯克（206）与里加（12）"
        self.assertGreater(f.width(long_name), check_mod.V660_FOCUS_NAME_SOFT_PX)
        self.assertGreater(style.name_units(long_name), 10)

    def test_name_style_rules(self):
        self.assertEqual([v for v in style.style_violations("光复莫斯科", "国策名") if not v.startswith("name_len")], [])
        self.assertNotEqual(style.style_violations("第二幕：路线深化", "国策名"), [])


class LiveTreeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cn = load_loc(CN_DIR)
        cls.en = load_loc(EN_DIR)
        cls.ids = focus_ids()

    def _focus_desc_keys(self):
        for fid in sorted(self.ids):
            key = fid + "_desc"
            if key in self.cn:
                yield fid, key

    def test_no_placeholder_outside_route_trees(self):
        bad = [k for fid, k in self._focus_desc_keys()
               if not fid.startswith(ROUTE_LANE_PREFIXES) and is_placeholder(self.cn[k][1])]
        self.assertEqual(bad, [], f"{len(bad)} placeholder focus descriptions: {bad[:10]}")

    def test_route_tree_placeholders_do_not_grow(self):
        left = [k for fid, k in self._focus_desc_keys()
                if fid.startswith(ROUTE_LANE_PREFIXES) and is_placeholder(self.cn[k][1])]
        self.assertLessEqual(len(left), ROUTE_LANE_PLACEHOLDERS_MAX)

    def test_no_focus_name_over_soft_or_hard_limit(self):
        items = check_mod._v660_text_width_items(check_mod._V660Index(MOD))
        self.assertEqual(items["focus_name_over_294px"], [])
        self.assertEqual(items["focus_name_over_220px"], [])

    def test_rewritten_descriptions_follow_style_guide(self):
        problems: list[str] = []
        checked = 0
        for fid, key in self._focus_desc_keys():
            if not fid.startswith(REWRITTEN_PREFIXES) or fid.startswith(ROUTE_LANE_PREFIXES):
                continue
            if not self.cn[key][0].startswith(REWRITTEN_FILES):
                continue
            checked += 1
            cn = self.cn[key][1]
            for v in style.style_violations(cn, "国策描述"):
                problems.append(f"{key} cn {v}")
            en = self.en.get(key, ("", ""))[1]
            if not en:
                problems.append(f"{key} english missing")
            for v in style.english_violations(en, "国策描述"):
                problems.append(f"{key} en {v}")
        self.assertGreaterEqual(checked, 400)
        self.assertEqual(problems, [], "\n".join(problems[:20]))

    def test_rewritten_names_are_short(self):
        problems: list[str] = []
        for fid in sorted(self.ids):
            if not fid.startswith(REWRITTEN_PREFIXES) or fid.startswith(ROUTE_LANE_PREFIXES) or fid not in self.cn:
                continue
            if not self.cn[fid][0].startswith(REWRITTEN_FILES):
                continue
            name = self.cn[fid][1]
            if style.name_units(name) > 10:
                problems.append(f"{fid} {name}")
            if fid in self.en:
                problems += [f"{fid} en {v}" for v in style.english_violations(self.en[fid][1], "国策名")]
        self.assertEqual(problems, [], "\n".join(problems[:20]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
