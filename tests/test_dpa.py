"""P-02：DPA 作为第二类可审文档。

钉住三件事：
1. DPA 走自己的六条清单，不再被主协议的 5 类必备条款判成"全缺"；
2. 全文不涉及跨境/审计时标 not_applicable，不报"缺失"；
3. 上传 DPA 时告警变成"已按数据条款清单审查"，不再要求补 DPA 本身。
"""
from __future__ import annotations

import unittest
from pathlib import Path

from src.completeness import check
from src.doc_type import classify

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "data" / "contracts" / "raw" / "dpa-sample.txt").read_text(encoding="utf-8")

# 一份"只有处理范围 + 子处理者"的最小 DPA：不涉跨境、不涉审计
MINIMAL = """数据处理协议（DPA）
本协议适用于供应商为客户处理个人数据。
一、供应商仅按客户指示处理数据，不得将数据用于其他目的。
二、子处理者：供应商更换子处理者应提前三十日通知客户。
三、删除：服务终止后三十日内返还并删除。
四、客户数据不得用于训练任何模型。
"""


class DpaChecklistTest(unittest.TestCase):
    def test_sample_uses_dpa_items_not_main_contract(self):
        items = check(SAMPLE, "dpa")
        ids = [i["rule_id"] for i in items]
        self.assertEqual(ids, ["D-1", "D-2", "D-3", "D-4", "D-5", "D-6"])
        self.assertFalse([i for i in ids if i.startswith("R19")], "DPA 不应出现主协议必备条款")

    def test_sample_missing_breach_notice(self):
        st = {i["rule_id"]: i["status"] for i in check(SAMPLE, "dpa")}
        self.assertEqual(st["D-6"], "missing")
        self.assertEqual(st["D-1"], "present")

    def test_absent_scenario_is_not_applicable(self):
        st = {i["rule_id"]: i["status"] for i in check(MINIMAL, "dpa")}
        self.assertEqual(st["D-2"], "not_applicable", "全文不提跨境时不应报缺失")
        self.assertEqual(st["D-5"], "not_applicable", "全文不提审计时不应报缺失")

    def test_train_ban_is_not_flagged(self):
        st = {i["rule_id"]: i["status"] for i in check(SAMPLE, "dpa")}
        self.assertEqual(st["D-3"], "present")

    def test_dpa_warning_does_not_ask_for_dpa(self):
        dt = classify("数据处理附录（DPA）\n本附录为《客户协议》的组成部分。")
        self.assertEqual(dt.type, "dpa")
        self.assertIn("已按数据条款清单审查", dt.warning or "")
        self.assertNotIn("请补充上传《DPA》", dt.warning or "")

    def test_main_contract_still_uses_r19(self):
        items = check((ROOT / "data" / "contracts" / "raw" / "zoom-terms.txt").read_text(
            encoding="utf-8", errors="replace"), "customer-agreement")
        self.assertTrue(any(i["rule_id"].startswith("R19") for i in items))





class DpaReportWiringTest(unittest.TestCase):
    """P-02 接线：报告里要出现 DPA 清单，结论不能是"信息不足"。"""

    def test_markdown_has_dpa_section(self):
        from src.doc_type import classify
        from src.detector import detect
        from src.report import render_markdown
        text = open("data/contracts/raw/dpa-sample.txt", encoding="utf-8").read()
        md = render_markdown(text, detect(text), classify(text))
        self.assertIn("## DPA 数据条款核查", md)
        self.assertIn("D-6", md)
        self.assertNotIn("## 完整性核查", md)

    def test_json_verdict_is_not_insufficient(self):
        from src.doc_type import classify
        from src.detector import detect
        from src.report import render_json
        text = open("data/contracts/raw/dpa-sample.txt", encoding="utf-8").read()
        rep = render_json(text, detect(text), classify(text))
        self.assertEqual(rep["doc_type"], "dpa")
        self.assertNotEqual(rep["verdict"]["code"], "insufficient")
        self.assertNotEqual(rep["verdict"]["code"], "pass")
    def test_tos_still_not_applicable(self):
        from src.doc_type import classify
        from src.detector import detect
        from src.report import render_json
        text = open("data/contracts/raw/asana-terms.txt", encoding="utf-8").read()
        rep = render_json(text, detect(text), classify(text))
        # ToS 仍走"不适用"分支：清单只有一条 not_applicable，不套 DPA 六项
        self.assertEqual(len(rep["completeness"]), 1)
        self.assertEqual(rep["completeness"][0]["status"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
