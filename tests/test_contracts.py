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
