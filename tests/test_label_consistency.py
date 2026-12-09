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


if __name__ == "__main__":
    unittest.main()
