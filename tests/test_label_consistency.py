"""前后端结论文案必须一致：同一份合同，接口说一套、界面说另一套，就是事故。

这条测试盯的是历史上真发生过的一次漂移：
  src/verdict.py 写「不建议按现文本签署」，web/static/js/app.js 写「不建议按本文签署」，
  于是演示脚本念的是 A、屏幕上显示的是 B；更严重的是前端缺 pass/caution 两码，
  干净合同的结论在界面上退化成「—」。
"""
from __future__ import annotations

import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.verdict import _VERDICT  # noqa: E402

APP_JS = ROOT / "web" / "static" / "js" / "app.js"

# 前端 const VERDICT = { pass: { label: '...' }, ... };
_ENTRY = re.compile(r"(\w+):\s*\{\s*label:\s*'([^']*)'")
# 前端 const SEV = { high: '高', ... };（值可能是中文或英文单引号串）
_ENTRY2 = re.compile(r"(\w+):\s*'([^']*)'")


def frontend_labels() -> dict[str, str]:
    src = APP_JS.read_text(encoding="utf-8")
    block = src.split("const VERDICT = {", 1)[1].split("\n};", 1)[0]
    return {code: label for code, label in _ENTRY.findall(block)}


class VerdictLabelConsistencyTest(unittest.TestCase):
    def test_same_code_set(self):
        be = set(_VERDICT)
        fe = set(frontend_labels())
        self.assertEqual(be, fe, f"后端有而前端缺：{be - fe}；前端多出：{fe - be}")

    def test_same_labels(self):
        fe = frontend_labels()
        for code, item in _VERDICT.items():
            self.assertIn(code, fe, code)
            self.assertEqual(item["label"], fe[code], f"{code} 文案前后端不一致")

    def test_no_legal_conclusion_words(self):
        """结论标签不许出现“可以签/不能签/无效/违法”这类替法务下判断的措辞。

        advice 里允许“能不能签”这类提示语，所以 advice 只禁最硬的两个词。
        """
        for code, item in _VERDICT.items():
            for w in ("可以签", "不能签", "无效", "违法", "必须签"):
                self.assertNotIn(w, item["label"], f"{code}.label 含 {w}")
            for w in ("无效", "违法"):
                self.assertNotIn(w, item["advice"], f"{code}.advice 含 {w}")


class SeverityLabelConsistencyTest(unittest.TestCase):
    """严重度中文映射同样是前后端各一份拷贝，历史上漂过一次（mid vs medium 导致 Word 导出整列空白）。"""

    def test_same_map_as_exporter(self):
        from src.exportdoc import SEVERITY_ZH

        src = APP_JS.read_text(encoding="utf-8")
        block = src.split("const SEV = {", 1)[1].split("};", 1)[0]
        fe = dict(_ENTRY2.findall(block))
        self.assertEqual(SEVERITY_ZH, fe, "exportdoc.SEVERITY_ZH 与 app.js SEV 不一致")

    def test_covers_every_rule_severity(self):
        from src.rules import RULES

        severities = {r["severity"] for r in RULES}
        src = APP_JS.read_text(encoding="utf-8")
        block = src.split("const SEV = {", 1)[1].split("};", 1)[0]
        fe = {k for k, _ in _ENTRY2.findall(block)}
        self.assertEqual(severities, fe, f"规则里的严重度 {severities} 与前端 {fe} 不齐")


if __name__ == "__main__":
    unittest.main()
