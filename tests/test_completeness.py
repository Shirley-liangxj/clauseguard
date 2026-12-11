"""完整性核查（R19/R20/R21）断言集。

这三条和 R01–R18 不同：它们查的是「本该有的条款在不在」「权利是否单向」「金额是否自相矛盾」，
本质上查「缺失」，关键词命中器做不到，所以单开通路。这组断言守两件事：
1. 齐全的合同不误报；
2. 缺什么必须如实报出来，不能因为正则写松了就说「都有」。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.completeness import check, summary  # noqa: E402

FULL = """
软件采购合同

1. 验收
甲方应在乙方交付后十日内完成验收，验收标准见附件一；未通过验收的，乙方应在七日内整改。

2. 通知与送达
双方确认通知地址如下，任何通知以送达之日为生效日，送达方式包括电子邮件与快递。

3. 开票与税率
乙方应开具税率为 6% 的增值税专用发票，甲方在收到发票后三十日内付款。

4. 我方解除权
甲方有权在提前三十日书面通知乙方后终止本协议，并按未使用服务期比例要求退还已付费用。

5. 附件效力
本协议附件与主协议具有同等效力，冲突时以主协议为准。

6. 金额
本合同总价为人民币壹拾万元整（¥100,000.00）。
"""

ONE_SIDED = """
服务协议

1. 终止
供应商有权在提前十五日通知的情况下暂停或终止服务，无需承担违约责任。

2. 金额
本合同总价为人民币贰拾万元整（¥200,000.00）。
"""

MONEY_BAD = """
采购订单

1. 价款
本合同总价为人民币壹拾万元整（¥120,000.00），甲方分两期支付。
"""


class CompletenessTest(unittest.TestCase):
    def test_full_contract_has_no_false_alarm(self):
        items = check(FULL, "sales-agreement")
        bad = [i for i in items if i["status"] != "present"]
        self.assertFalse(bad, f"齐全合同被误报：{[(i['rule_id'], i['status']) for i in bad]}")

    def test_missing_clauses_are_reported(self):
        items = check(ONE_SIDED, "")
        s = summary(items)
        self.assertLess(s["required_present"], s["required_total"])
        ids = {i["rule_id"] for i in items if i["status"] == "missing"}
        self.assertIn("R19-1", ids)  # 没有验收标准
        self.assertIn("R19-2", ids)  # 没有送达条款

    def test_one_sided_termination(self):
        items = check(ONE_SIDED, "")
        r20 = [i for i in items if i["rule_id"] == "R20"]
        self.assertTrue(r20 and r20[0]["status"] == "asymmetric", items)

    def test_money_case_mismatch(self):
        items = check(MONEY_BAD, "")
        r21 = [i for i in items if i["rule_id"] == "R21"]
        self.assertTrue(r21 and r21[0]["status"] == "mismatch", items)
        self.assertIn("120,000", r21[0]["evidence"])


class CnAmountTest(unittest.TestCase):
    """R21 的地基：大写金额解析错了，会把「一致」判成「不一致」。"""

    def test_parse(self):
        from src.completeness import parse_cn_amount
        cases = {
            "壹万元": 10000, "伍仟元": 5000, "壹拾万元": 100000,
            "壹佰贰拾叁万元": 1230000, "贰万叁仟肆佰伍拾陆元": 23456,
        }
        for s, expect in cases.items():
            with self.subTest(s=s):
                self.assertEqual(parse_cn_amount(s), float(expect))

    def test_garbage(self):
        from src.completeness import parse_cn_amount
        self.assertIsNone(parse_cn_amount("你好"))

    def test_clean_contract_has_no_phantom_risk(self):
        """齐全且对称的合同只出 5 条必备项，不许凭空造 R20/R21。"""
        items = check(FULL, "sales-agreement")
        self.assertEqual(len(items), 5, [i["rule_id"] for i in items])
        self.assertEqual(summary(items)["risk_count"], 0)

    def test_days_are_not_amounts(self):
        """「服务期 30 日」不能当成小写金额，否则每份带期限的合同都会误报 R21。"""
        text = "服务期 30 日。本合同总价为人民币壹万元整（¥10,000.00）。"
        items = check(text, "")
        self.assertFalse([i for i in items if i["rule_id"] == "R21"], items)


class TestGates(unittest.TestCase):
    """A-1c 的两道门控：文档类型 / 语言。报错说清楚，比报错数字更重要。"""

    def test_tos_not_judged_missing(self):
        from src.completeness import check
        items = check("本条款适用于您对服务的使用。我们可随时暂停您的账户。", "user-tos")
        self.assertEqual(len(items), 1, items)
        self.assertEqual(items[0]["status"], "not_applicable")

    def test_english_unsupported(self):
        from src.completeness import check
        items = check("This Master Services Agreement is entered into by and between "
                      "the parties as of the effective date. " * 5, "customer-agreement")
        self.assertEqual(len(items), 1, items)
        self.assertEqual(items[0]["status"], "unsupported")

    def test_single_source_r19_4_vs_r20(self):
        """同一份文本里，R19-4「我方有终止权」与 R20「单向解除」不得互相打架。"""
        from src.completeness import check
        text = ("客户有权提前三十日书面通知终止本协议。供应商有权在任何时候暂停或终止服务。")
        items = {i["rule_id"]: i["status"] for i in check(text, "customer-agreement")}
        self.assertEqual(items["R19-4"], "present")
        self.assertNotEqual(items.get("R20"), "asymmetric", items)


class TestRealFixtures(unittest.TestCase):
    """用真实合同当 fixture：人造样张只能证明"规则会响"，证明不了"真合同上不误报"。"""

    def _load(self, name):
        return (ROOT / "data" / "contracts" / "raw" / name).read_text(encoding="utf-8", errors="replace")

    def test_zoom_msa(self):
        from src.completeness import check
        items = {i["rule_id"]: i["status"] for i in check(self._load("zoom-terms.txt"), "customer-agreement")}
        self.assertEqual(items["R19-3"], "present")          # 数据保护确实写了
        # 精确钉住「同一来源」：R19-4 必须是 present，且 R20 不能是 asymmetric。
        # 旧写法 assertIn("present", [R19-4, R20]) 在 R19-4=missing、R20=present 时也会通过——正是旧 bug 的形状。
        self.assertEqual(items["R19-4"], "present")
        self.assertNotEqual(items.get("R20"), "asymmetric")
        self.assertEqual(items["R19-5"], "present")          # 订单与主协议冲突条款（Reviewer 指出的漏报）
        self.assertEqual(items["R19-1"], "not_applicable")   # MSA 验收标准在 SOW/订单，不报 high missing

    def test_your_right_and_supplier_suspend_single_source(self):
        """「您有权…终止。供应商有权暂停。」——旧 bug 的最小复现。"""
        from src.completeness import check
        items = {i["rule_id"]: i["status"] for i in check(
            "您有权提前三十日书面通知终止本合同。供应商有权暂停服务。", "customer-agreement")}
        self.assertEqual(items["R19-4"], "present")
        self.assertNotEqual(items.get("R20"), "asymmetric")

    def test_unknown_type_gated(self):
        """无抬头片段：T-12 允许风险档照常出结论，但完整性不能报 0/5。"""
        from src.completeness import check, summary
        items = check("这是一段没有抬头的合同片段，甲方应于十日内付款。", "unknown")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "not_applicable")
        self.assertEqual(summary(items)["required_total"], 0)

    def test_asana_tos_gated(self):
        from src.completeness import check, summary
        items = check(self._load("asana-terms.txt"), "user-tos")
        self.assertEqual(items[0]["status"], "not_applicable")
        s = summary(items)
        self.assertEqual(s["required_total"], 0)             # 门控项不进分母
        self.assertEqual(s["risk_count"], 0)                 # 也不当成风险


class TerminationWordingTest(unittest.TestCase):
    """R20 不能只认「供应商有权终止」一种写法（这是漏报，不是误报）。"""

    def test_both_sides_yi_fang(self):
        t = "甲方有权提前三十日书面通知终止本协议；乙方有权提前十五日通知终止。"
        r20 = [i for i in check(t) if i["rule_id"] == "R20"]
        self.assertTrue(r20 and r20[0]["status"] == "present", r20)

    def test_supplier_only_is_flagged(self):
        t = "乙方有权提前十五日通知暂停或终止服务，无需承担违约责任。"
        r20 = [i for i in check(t) if i["rule_id"] == "R20"]
        self.assertTrue(r20 and r20[0]["status"] == "asymmetric", r20)

    def test_buyer_only_is_not_flagged(self):
        """只给买方留解除权，不算对买方不利。"""
        t = "甲方有权提前三十日书面通知终止本协议，乙方不得单方终止。"
        r20 = [i for i in check(t) if i["rule_id"] == "R20"]
        self.assertFalse([i for i in r20 if i["status"] == "asymmetric"], r20)


class VerdictGateTest(unittest.TestCase):
    """完整性高危必须压结论，但不许动风险分。"""

    def test_gate_one_high(self):
        from src.verdict import apply_completeness_gate
        v = apply_completeness_gate({"code": "pass", "label": "x", "advice": "y"}, 1)
        self.assertEqual(v["code"], "negotiate")
        self.assertEqual(v["gated_by"], "completeness")
        self.assertIn("不含这一类", v["advice"])

    def test_gate_two_high(self):
        from src.verdict import apply_completeness_gate
        self.assertEqual(apply_completeness_gate({"code": "pass"}, 2)["code"], "reject")

    def test_gate_never_softens(self):
        from src.verdict import apply_completeness_gate
        self.assertEqual(apply_completeness_gate({"code": "reject"}, 1)["code"], "reject")
        self.assertEqual(apply_completeness_gate({"code": "caution"}, 0)["code"], "caution")

    def test_insufficient_not_gated(self):
        from src.verdict import apply_completeness_gate
        v = apply_completeness_gate({"code": "insufficient"}, 3)
        self.assertEqual(v["code"], "insufficient")

    def test_render_json_keeps_risk_score(self):
        """结论被压了，风险分仍是 R01–R18 的原值（对外数字口径不变）。"""
        from src.doc_type import classify
        from src.report import render_json
        t = "软件采购合同\n甲方有权提前三十日书面通知终止本协议；乙方有权提前十五日通知终止。\n本合同总价为人民币壹拾万元整（¥120,000.00）。"
        r = render_json(t, [], classify(t))
        self.assertEqual(r["risk_score"], 0)
        self.assertEqual(r["verdict"]["code"], "negotiate")
        self.assertEqual(r["verdict"]["gated_by"], "completeness")


if __name__ == "__main__":
    unittest.main()
