"""离线单元测试：结论引擎 `src/verdict.py` 的公开口径。

这些阈值是所有对外数字的"最后一公里"——报告上写"不建议签署"还是"可签署"，
全由 `summarize()` 这几个比较决定，所以单独钉死。不需要联网、不需要 pytest。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.verdict import MUST_TALK, summarize  # noqa: E402


def _f(rule_id: str, severity: str, layer: str = "L1") -> dict:
    return {"rule_id": rule_id, "name": f"条款{rule_id}", "severity": severity,
            "layer": layer, "subclass": "", "quote": f"原文{rule_id}"}


class ThresholdTest(unittest.TestCase):
    def test_no_findings_is_pass(self):
        v = summarize([])
        self.assertEqual(v["verdict"]["code"], "pass")
        self.assertEqual(v["risk_score"], 0)

    def test_one_medium_is_still_pass(self):
        """中风险只有 1 条时不算吵闹，口径是「中 ≥ 2 才降级」。"""
        self.assertEqual(summarize([_f("R05", "medium")])["verdict"]["code"], "pass")

    def test_two_medium_is_caution(self):
        v = summarize([_f("R05", "medium"), _f("R06", "medium")])
        self.assertEqual(v["verdict"]["code"], "caution")

    def test_low_never_lowers_verdict(self):
        """低风险再多也只影响分数，不改变「风险较低」的结论。"""
        v = summarize([_f("R18", "low") for _ in range(5)])
        self.assertEqual(v["verdict"]["code"], "pass")
        self.assertEqual(v["risk_score"], 10)

    def test_one_high_is_negotiate(self):
        self.assertEqual(summarize([_f("R01", "high")])["verdict"]["code"], "negotiate")

    def test_two_high_is_still_negotiate(self):
        v = summarize([_f("R01", "high"), _f("R02", "high")])
        self.assertEqual(v["verdict"]["code"], "negotiate")

    def test_three_high_is_reject(self):
        v = summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)])
        self.assertEqual(v["verdict"]["code"], "reject")

    def test_risk_score_capped_at_100(self):
        """7 条高 = 105，必须截到 100；6 条高 = 90 不截。"""
        six = summarize([_f(f"R0{i}", "high") for i in range(1, 7)])
        seven = summarize([_f(f"R0{i}", "high") for i in range(1, 8)])
        self.assertEqual(six["risk_score"], 90)
        self.assertEqual(seven["risk_score"], 100)

    def test_weights_mix(self):
        """高6 中3 低1 = 15*6+6*3+2*1 = 110 → 100（E2E 实跑的那份 Zoom 合同）。"""
        fs = ([_f(f"R0{i}", "high") for i in range(1, 7)]
              + [_f(f"R1{i}", "medium") for i in range(1, 4)]
              + [_f("R18", "low")])
        v = summarize(fs)
        self.assertEqual(v["risk_score"], 100)
        self.assertEqual(v["counts"], {"high": 6, "medium": 3, "low": 1})
        self.assertEqual(v["verdict"]["code"], "reject")


class DocTypeGateTest(unittest.TestCase):
    def test_customer_agreement_gets_real_verdict(self):
        v = summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)], doc_type="customer-agreement")
        self.assertEqual(v["verdict"]["code"], "reject")

    def test_non_agreement_becomes_insufficient(self):
        """SLA 这类既非主协议、也没有独立审查清单的，仍给"信息不足"。
        DPA 与订单表已各自走独立分支（P-02 / P-03），不在本测试范围。"""
        """ToS/DPA/SLA 这类**已识别**的非主协议，即便命中一堆高风险，也不能给签署建议。

        `unknown` 不在此列：它是"没认出来"而不是"认出来不是合同"，按 P-02 改为照常出结论
        （见 TestUnknownDocType）。"""
        for t in ("user-tos", "sla"):
            v = summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)], doc_type=t)
            self.assertEqual(v["verdict"]["code"], "insufficient", t)

    def test_insufficient_still_reports_document_profile(self):
        """结论降级但条款画像要保留，否则用户看不出"为什么判不了"。"""
        v = summarize([_f("R01", "high")], doc_type="user-tos")
        self.assertEqual(v["total"], 1)
        self.assertEqual(v["counts"]["high"], 1)

    def test_none_doc_type_is_trusted(self):
        """doc_type 传 None 表示"不做闸门"（离线/单测路径），按风险照常判定。"""
        self.assertEqual(summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)], doc_type=None)
                         ["verdict"]["code"], "reject")


class DocTypeArgumentTest(unittest.TestCase):
    """doc_type 收 str；也接受 classify() 的 DocType，别把正常 MSA 静默判成"无法给出结论"。"""

    def test_accepts_doctype_object(self):
        from src.doc_type import DocType

        fs = [_f(f"R0{i}", "high") for i in (1, 2, 3)]
        dt = DocType(type="customer-agreement", warning=None)
        self.assertEqual(summarize(fs, dt)["verdict"]["code"], "reject")
        self.assertEqual(summarize(fs, dt), summarize(fs, "customer-agreement"))

    def test_doctype_with_non_agreement_type_still_gated(self):
        from src.doc_type import DocType

        fs = [_f(f"R0{i}", "high") for i in (1, 2, 3)]
        dt = DocType(type="user-tos", warning="这是终端用户条款")
        self.assertEqual(summarize(fs, dt)["verdict"]["code"], "insufficient")

    def test_rejects_nonsense_type(self):
        """传错类型就报错，不要静默给一个错误结论。"""
        for bad in (123, 1.5, ["customer-agreement"]):
            with self.assertRaises(TypeError, msg=repr(bad)):
                summarize([], bad)


class PresentationTest(unittest.TestCase):
    def test_top3_and_ordering(self):
        fs = [_f("R01", "low"), _f("R02", "high", "L3"), _f("R03", "medium"), _f("R04", "high")]
        v = summarize(fs)
        self.assertEqual(len(v["top3"]), 3)
        self.assertEqual([f["severity"] for f in v["top3"]], ["high", "high", "medium"])

    def test_must_talk_only_contains_listed_rules(self):
        fs = [_f("R05", "high"), _f("R02", "medium"), _f("R18", "low")]
        v = summarize(fs)
        ids = [f["rule_id"] for f in v["must_talk"]]
        self.assertEqual(ids, ["R02"])  # R05/R18 不在 MUST_TALK
        self.assertTrue(set(ids) <= MUST_TALK)

    def test_by_layer_has_all_layers_even_when_empty(self):
        v = summarize([_f("R01", "high")])
        self.assertEqual(len(v["by_layer"]), 4)
        self.assertEqual(sum(x["total"] for x in v["by_layer"]), 1)


if __name__ == "__main__":
    unittest.main()


class TestUnknownDocType(unittest.TestCase):
    """P-02（2026-12-10 线上实测）：粘贴片段没有抬头 -> doc_type=unknown，
    以前一律给 insufficient，把已经找到的风险条款全吞掉。"""

    def test_unknown_with_high_gives_negotiate(self):
        v = summarize([_f("R01", "high")], "unknown")
        self.assertEqual(v["verdict"]["code"], "negotiate")

    def test_unknown_with_three_high_gives_reject(self):
        v = summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)], "unknown")
        self.assertEqual(v["verdict"]["code"], "reject")

    def test_unknown_never_says_pass(self):
        # 只有低风险也不能说"可签"：连是不是合同都没确认
        v = summarize([_f("R18", "low")], "unknown")
        self.assertNotEqual(v["verdict"]["code"], "pass")
        self.assertEqual(v["verdict"]["code"], "caution")

    def test_unknown_without_findings_stays_insufficient(self):
        v = summarize([], "unknown")
        self.assertEqual(v["verdict"]["code"], "insufficient")

    def test_user_tos_still_insufficient(self):
        v = summarize([_f(f"R0{i}", "high") for i in (1, 2, 3)], "user-tos")
        self.assertEqual(v["verdict"]["code"], "insufficient")

    def test_order_form_gets_business_verdict(self):
        # P-03：订单表按商务条款给结论，并在建议里写明"不单独审"
        v = summarize([_f("R01", "high")], "order-form")
        self.assertEqual(v["verdict"]["code"], "negotiate")
        self.assertIn("订单表只审商务条款", v["verdict"]["advice"])
        self.assertEqual(summarize([], "order-form")["verdict"]["code"], "caution")

    def test_dpa_gets_data_clause_verdict(self):
        # P-02：DPA 有数据条款就按条数给结论，不再一律"信息不足"
        v = summarize([_f("R01", "high")], "dpa")
        self.assertEqual(v["verdict"]["code"], "negotiate")
        # 但绝不出现"风险较低"——DPA 单看数据条款不能支撑"整体可签"
        low = summarize([], "dpa")
        self.assertEqual(low["verdict"]["code"], "caution")

    def test_none_keeps_old_behaviour(self):
        v = summarize([_f("R01", "high")])
        self.assertEqual(v["verdict"]["code"], "negotiate")
