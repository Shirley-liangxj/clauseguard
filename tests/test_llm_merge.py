"""离线单元测试：LLM 精修的「只删不增」契约。

用标准库 unittest，不需要 pytest，也不联网——直接替换 `src.llm._decide`
模拟模型回复，因此可以在任何机器上 `python -m unittest discover -s tests` 跑。

守住的三条契约：
1. 模型只回部分 decisions 时，未提到的候选必须保留（宁多勿漏）；
2. 模型明确 keep=false 的候选才进入 dropped，且理由来自模型；
3. 模型失败（_decide 返回 None）时全量保留，used_llm=False。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.llm as llm  # noqa: E402


def _cand(i: int) -> dict:
    return {
        "rule_id": f"R0{i}", "name": f"条款{i}", "severity": "high",
        "layer": "L1 商务层", "subclass": "L1.1", "quote": f"原文{i}",
    }


class RefineContractTest(unittest.TestCase):
    def setUp(self):
        self._orig = llm._decide
        self.cands = [_cand(i) for i in range(1, 6)]

    def tearDown(self):
        llm._decide = self._orig

    def test_partial_decisions_keep_unmentioned(self):
        """模型只评了 R01–R03，R04/R05 必须保留，且不能被标成「模型判定为误报」。"""
        llm._decide = lambda c, d="": [
            {"rule_id": "R01", "keep": True, "reason": "确实是风险"},
            {"rule_id": "R02", "keep": False, "reason": "引用场景不符"},
            {"rule_id": "R03", "keep": True, "reason": "确实是风险"},
        ]
        out = llm.refine_detailed(self.cands, "customer-agreement")
        kept = {f["rule_id"] for f in out["findings"]}
        dropped = {d["rule_id"] for d in out["dropped"]}
        self.assertEqual(kept, {"R01", "R03", "R04", "R05"})
        self.assertEqual(dropped, {"R02"})
        self.assertTrue(out["used_llm"])

    def test_full_decisions_unchanged(self):
        """模型全量返回时，删除集合与理由保持原样（防止改坏主路径）。"""
        llm._decide = lambda c, d="": [
            {"rule_id": "R01", "keep": True},
            {"rule_id": "R02", "keep": False, "reason": "供应商可随时终止，不构成缺陷"},
            {"rule_id": "R03", "keep": True},
            {"rule_id": "R04", "keep": True},
            {"rule_id": "R05", "keep": True},
        ]
        out = llm.refine_detailed(self.cands)
        self.assertEqual([f["rule_id"] for f in out["findings"]], ["R01", "R03", "R04", "R05"])
        self.assertEqual([d["rule_id"] for d in out["dropped"]], ["R02"])
        self.assertEqual(out["dropped"][0]["reason"], "供应商可随时终止，不构成缺陷")

    def test_llm_failure_passthrough(self):
        """模型失败返回 None → 全量透传，不能因为失败而静默漏条款。"""
        llm._decide = lambda c, d="": None
        out = llm.refine_detailed(self.cands)
        self.assertEqual(len(out["findings"]), 5)
        self.assertEqual(out["dropped"], [])
        self.assertFalse(out["used_llm"])

    def test_empty_candidates(self):
        out = llm.refine_detailed([])
        self.assertEqual(out, {"findings": [], "dropped": [], "used_llm": False})


if __name__ == "__main__":
    unittest.main()
