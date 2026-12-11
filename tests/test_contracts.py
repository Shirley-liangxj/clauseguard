"""埋雷断言集：三份人造合同 × 15 条预期命中。

为什么要有：之前只有「样例合同跑出来的数」，改一条信号词就可能悄悄丢雷。
这组断言把「哪份合同该抓到哪条」钉死，改检测逻辑后一条命令就能看出退步。

注意：合同是人造的（tests/fixtures_contracts.py），只用于回归，不能当证据。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.detector import detect  # noqa: E402
from src.verdict import summarize  # noqa: E402
from tests.fixtures_contracts import CONTRACTS  # noqa: E402
from src.doc_type import classify  # noqa: E402


class EmbeddedContractTest(unittest.TestCase):
    def test_each_contract_catches_its_mines(self):
        for name, (text, expected) in CONTRACTS.items():
            with self.subTest(contract=name):
                got = {f["rule_id"] for f in detect(text)}
                missing = expected - got
                self.assertFalse(missing, f"{name} 漏抓：{sorted(missing)}（抓到 {sorted(got)}）")

    def test_all_findings_have_quote_and_layer(self):
        for name, (text, _) in CONTRACTS.items():
            with self.subTest(contract=name):
                for f in detect(text):
                    self.assertTrue(f["quote"].strip(), f"{name} {f['rule_id']} 没有原文引用")
                    self.assertIn(f["layer"], {"L1", "L2", "L3", "L4"})

    def test_verdict_is_not_sign_for_any_contract(self):
        """三份都埋了雷，结论不应该是「可以直接签」。"""
        for name, (text, _) in CONTRACTS.items():
            with self.subTest(contract=name):
                s = summarize(detect(text), "sales-agreement")
                self.assertNotEqual(s["verdict"], "sign", f"{name} 埋了雷却被判可直接签")


if __name__ == "__main__":
    unittest.main()


class DocTypeFallbackTest(unittest.TestCase):
    """中文合同标题不写 MSA/客户协议，只写「服务协议/采购合同」。

    2026-12-11 加的兜底：出现甲方/乙方，或供应商+客户，就按采购主协议处理；
    否则这三份埋雷合同会被判 unknown、结论永远「信息不足」，线上实测对不上。
    """

    def test_chinese_party_titles_are_buyer_agreements(self):
        for name, (text, _) in CONTRACTS.items():
            with self.subTest(contract=name):
                self.assertEqual(classify(text).type, "customer-agreement")

    def test_user_only_text_is_user_tos(self):
        # 2026-12-11 改：这是给终端用户的单方条款（ToS），不是「认不出来」。
        # 原来判 unknown 会让消费者协议永远显示「信息不足」，对采购场景没有帮助。
        text = "欢迎使用本服务。您同意遵守以下使用条款，我们可随时修改本条款。"
        self.assertEqual(classify(text).type, "user-tos")
