"""P-01 一页纸决策摘要的测试。

钉住三件事：
1. 灯只由 verdict 映射（不新造风险等级）；
2. 第一页最多 5 条，低危不进（防止"必改"被稀释）；
3. 定位缺失时显式写「未编号」，不空着。
"""
from __future__ import annotations

import unittest

from src.summary import build


def _report(**kw):
    base = {
        "verdict": "negotiate",
        "counts": {"high": 2, "mid": 3, "low": 4},
        "findings": [],
        "completeness": [],
        "completeness_summary": {"missing_count": 1},
        "doc_type": "customer-agreement",
        "doc_type_zh": "采购主协议",
    }
    base.update(kw)
    return base


def _f(rid, sev="high", clause="5.2", sig="may increase"):
    return {
        "rule_id": rid,
        "name": f"规则{rid}",
        "severity": sev,
        "layer": "L1",
        "layer_name": "商务与价格",
        "quote": f"{rid} 的原文片段",
        "suggestion": f"{rid} 的建议改法",
        "matched_signals": [sig],
        "locator": {"clause": clause, "offset": 120},
    }


class OnePagerTest(unittest.TestCase):
    def test_light_comes_from_verdict(self):
        # 必须遍历 verdict.py 里真实的五个 code；早前测的是不存在的 "sign"（Reviewer 13:43 P0）
        for v, light in [("pass", "green"), ("caution", "green"), ("negotiate", "amber"),
                         ("reject", "red"), ("insufficient", "grey")]:
            out = build(_report(verdict=v))
            self.assertEqual(out["light"], light, v)
            if v == "insufficient":
                self.assertIn("材料不足", out["light_text"])
            else:
                self.assertNotIn("材料不足", out["light_text"])

    def test_pass_and_caution_say_can_sign(self):
        for v in ("pass", "caution"):
            out = build(_report(verdict=v, findings=[_f("R01", "medium")]))
            self.assertIn("可以签", out["headline"], v)
            self.assertEqual(out["extra_high"], 0)

    def test_cap_is_five_and_low_excluded(self):
        findings = [_f(f"R{i:02d}", "high") for i in range(4)]
        findings += [_f(f"R{i:02d}", "medium") for i in range(4, 8)]
        findings += [_f("R99", "low")]
        out = build(_report(findings=findings))
        self.assertEqual(len(out["must_fix"]), 5)
        self.assertEqual(out["must_fix_count"], 8)  # 8 条高/中危，低危不进
        self.assertNotIn("R99", [i["rule_id"] for i in out["must_fix"]])

    def test_missing_locator_says_unnumbered(self):
        out = build(_report(findings=[_f("R01", clause="")]))
        self.assertEqual(out["must_fix"][0]["clause"], "未编号")
        self.assertEqual(out["missing_locator"], 1)

    def test_completeness_missing_enters_page(self):
        out = build(_report(completeness=[{
            "rule_id": "R19-1", "name": "付款条款", "status": "missing",
            "severity": "high", "why": "没有付款条款就无法主张付款",
            "advice": "补一条付款条款", "evidence": "全文未找到",
        }]))
        self.assertEqual(out["must_fix"][0]["source"], "必备条款")
        self.assertEqual(out["must_fix"][0]["name"], "付款条款")


class OnePagerOnRealContractsTest(unittest.TestCase):
    """内置两份真实合同都要能出这一页（P-01 验收第 1 条）。"""

    ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]

    def _report_for(self, name):
        from src.detector import detect
        from src.doc_type import classify
        from src.report import render_json

        text = (self.ROOT / "data" / "contracts" / "raw" / name).read_text(
            encoding="utf-8", errors="replace")
        dt = classify(text)
        return render_json(text, detect(text), dt, source=name)

    def test_zoom_is_red_with_five_items(self):
        out = build(self._report_for("zoom-terms.txt"))
        self.assertEqual(out["light"], "red")
        self.assertIn("不建议按现文本签", out["headline"])
        self.assertEqual(out["shown_count"], 5)
        # 6 高 4 中 1 低：低危不进第一页；没展开的是 1 条高 + 4 条中，
        # 不能把没展开的高危一律标成"中风险"（Reviewer 13:43 P1）
        self.assertEqual(out["must_fix_count"], 10)
        self.assertEqual(out["extra_high"], 1)
        self.assertEqual(out["extra_medium"], 4)
        self.assertEqual(out["extra_high"] + out["extra_medium"], out["must_fix_count"] - 5)
        self.assertTrue(all(i["clause"] != "" for i in out["must_fix"]))

    def test_asana_is_grey_and_says_insufficient(self):
        out = build(self._report_for("asana-terms.txt"), title="asana")
        self.assertEqual(out["light"], "grey")
        # 2026-12-11 改：ToS 不是"材料不足/传错了"，而是对方单方条款——
        # 用户看"材料不足"会以为要重传，实际重传也没用。
        self.assertIn("单方条款", out["headline"])
        self.assertLessEqual(len(out["must_fix"]), 5)
        self.assertEqual(out["title"], "asana")

    def test_docx_first_page_is_one_pager(self):
        from docx import Document
        import io as _io
        from src.exportdoc import build_docx

        rep = self._report_for("zoom-terms.txt")
        data = build_docx({"title": "zoom", "report": rep, "risk_score": 88,
                           "total": 5, "high": 2, "mid": 2, "low": 1},
                          {"name": "测试", "company": "X"})
        doc = Document(_io.BytesIO(data))
        texts = [p.text for p in doc.paragraphs]
        idx = next(i for i, t in enumerate(texts) if "一页纸结论" in t)
        detail_idx = next(i for i, t in enumerate(texts) if t.startswith("二、条款明细"))
        self.assertLess(idx, detail_idx, "一页纸必须在明细之前")


if __name__ == "__main__":
    unittest.main()
