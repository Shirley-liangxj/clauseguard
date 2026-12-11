"""完整性核查的回归测试（纯离线，不联网）。

覆盖三件事：
  1) 中文大写金额解析（R21 的地基，错了会把一致判成不一致）；
  2) 必备条款：有就 present、没有就 missing（R19）；
  3) 单向解除权与大小写不一致能否报出来（R20 / R21）。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.completeness import check, parse_cn_amount, summary  # noqa: E402


def _ids(items, status=None):
    return [i["rule_id"] for i in items if status is None or i["status"] == status]


class CnAmountTest(unittest.TestCase):
    def test_basic(self):
        cases = {
            "壹万元": 10000,
            "伍仟元": 5000,
            "壹佰贰拾叁万元": 1230000,
            "壹拾万元": 100000,
            "贰万叁仟肆佰伍拾陆元": 23456,
            "壹亿贰仟万元": 120000000,
        }
        for s, expect in cases.items():
            with self.subTest(s=s):
                self.assertEqual(parse_cn_amount(s), float(expect))

    def test_garbage_returns_none(self):
        self.assertIsNone(parse_cn_amount("你好"))


FULL = """
第3条 验收标准：以甲方签署验收单为准，验收期为交付后 15 日。
第8条 通知与送达：双方通知地址如下，送达以到达为准。
第6条 开票：乙方应开具增值税专用发票，税率 6%。
第9条 客户有权提前 30 日书面通知终止本协议。
附件与本协议具有同等效力。
"""

THIN = "乙方提供 SaaS 服务，费用为每年 10 万元，到期自动续费。"


class RequiredClauseTest(unittest.TestCase):
    def test_full_contract_all_present(self):
        items = check(FULL)
        req = [i for i in items if i["rule_id"].startswith("R19-")]
        self.assertEqual(summary(items)["required_present"], summary(items)["required_total"], _ids(req))

    def test_thin_contract_reports_missing(self):
        items = check(THIN)
        missing = _ids(items, "missing")
        for rid in ("R19-1", "R19-2", "R19-3", "R19-4", "R19-5"):
            self.assertIn(rid, missing)
        self.assertEqual(summary(items)["risk_count"], 5)

    def test_present_items_are_still_returned(self):
        items = check(FULL)
        self.assertIn("present", {i["status"] for i in items})


class AsymmetryTest(unittest.TestCase):
    def test_supplier_only_termination_flagged(self):
        text = "供应商有权随时终止本服务，费用不予退还。"
        items = check(text)
        r20 = next(i for i in items if i["rule_id"] == "R20")
        self.assertEqual(r20["status"], "asymmetric")

    def test_both_sides_not_flagged(self):
        text = "供应商有权随时终止本服务。客户有权提前 30 日书面通知终止本协议。"
        items = check(text)
        r20 = next(i for i in items if i["rule_id"] == "R20")
        self.assertEqual(r20["status"], "present")


class AmountMismatchTest(unittest.TestCase):
    def test_mismatch(self):
        items = check("合同总金额为人民币（大写）壹万元整（¥12,000.00）。")
        r21 = [i for i in items if i["rule_id"] == "R21"]
        self.assertEqual(len(r21), 1, "大小写不一致必须报")
        self.assertIn("10,000", r21[0]["evidence"])

    def test_consistent(self):
        items = check("合同总金额为人民币（大写）壹万元整（¥10,000.00）。")
        self.assertEqual([i for i in items if i["rule_id"] == "R21"], [])

    def test_no_amount_no_claim(self):
        items = check(THIN)
        self.assertEqual([i for i in items if i["rule_id"] == "R21"], [])


if __name__ == "__main__":
    unittest.main()
