"""P-03：订单表只审商务条款，不拿主协议那套判它"缺必备条款"。"""
import unittest

from src.doc_type import classify
from src.detector import detect
from src.report import render_json, render_markdown

SAMPLE = "data/contracts/raw/order-form-sample.txt"


def _report():
    text = open(SAMPLE, encoding="utf-8").read()
    return render_json(text, detect(text), classify(text)), text


class OrderFormTest(unittest.TestCase):
    def test_classified_as_order_form(self):
        # 中文不加 \b：这份曾在 P-03 现场被判成 customer-agreement
        self.assertEqual(classify(open(SAMPLE, encoding="utf-8").read()).type, "order-form")

    def test_verdict_is_business_only(self):
        rep, _ = _report()
        self.assertNotEqual(rep["verdict"]["code"], "insufficient")
        self.assertIn("订单表只审商务条款", rep["verdict"]["advice"])

    def test_no_main_agreement_checklist(self):
        rep, _ = _report()
        ids = {i["rule_id"] for i in rep["completeness"]}
        self.assertNotIn("R19-1", ids)
        self.assertEqual(len(rep["completeness"]), 1)
        self.assertEqual(rep["completeness"][0]["status"], "not_applicable")

    def test_markdown_says_not_separately_reviewed(self):
        _, text = _report()
        md = render_markdown(text, detect(text), classify(text))
        self.assertIn("本表不单独判定", md)


class OrderFormFixtureTest(unittest.TestCase):
    """三份 fixture 钉住 Reviewer 的三条护栏（P-03）。"""

    CASES = ["order-form-sample.txt", "order-form-renew-7d.txt", "order-form-no-renew.txt"]

    def _rep(self, name):
        text = open("data/contracts/raw/" + name, encoding="utf-8").read()
        return render_json(text, detect(text), classify(text))

    def test_all_are_order_form_and_never_pass(self):
        for name in self.CASES:
            with self.subTest(name=name):
                rep = self._rep(name)
                self.assertEqual(rep["doc_type"], "order-form")
                self.assertNotEqual(rep["verdict"]["code"], "pass")
                self.assertIn("主协议请另行审查", rep["verdict"]["advice"])

    def test_short_notice_still_caught(self):
        # 通知期 7 天：续约风险照报，别因为"归为商务项"就放过
        ids = {f["rule_id"] for f in self._rep("order-form-renew-7d.txt")["findings"]}
        self.assertIn("R01", ids)

    def test_negated_renewal_not_reported(self):
        # 写了"不自动续约"就不能报 R01（否定词过滤回归）
        ids = {f["rule_id"] for f in self._rep("order-form-no-renew.txt")["findings"]}
        self.assertNotIn("R01", ids)


if __name__ == "__main__":
    unittest.main()


class R01NegationTest(unittest.TestCase):
    """2026-12-11 Reviewer 复验：R01 否定要按句处理，不能跨句压掉肯定句。"""

    def _ids(self, text):
        from src.detector import detect
        return [f["rule_id"] for f in detect(text)]

    def test_cancel_auto_renew_is_not_a_finding(self):
        self.assertNotIn("R01", self._ids("双方可取消自动续约。"))

    def test_negation_does_not_swallow_next_sentence(self):
        ids = self._ids("本订单不自动续约。附件：其他服务自动续约 12 个月。")
        self.assertIn("R01", ids)


    def test_double_negative_is_auto_renew(self):
        # "不终止自动续约" = 到期自动续，反而是风险，不能当否定词杀掉
        self.assertIn("R01", self._ids("任何一方不终止自动续约的，视为续约。"))

    def test_unless_clause_with_negation_is_not_a_finding(self):
        self.assertNotIn("R01", self._ids("除非提前30日通知，否则本协议不自动续约。"))

    def test_positive_auto_renew_still_reported(self):
        self.assertIn("R01", self._ids("本协议自动续约 12 个月。"))
