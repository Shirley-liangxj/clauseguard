"""自检脚本自己的测试：一个"永远不会报错"的检查等于没有检查。

用临时 md 文件当样本，验证 `scripts/selfcheck.py` 的三条判定确实能红能绿：
裸引姊妹数字要报错、带限定词不报错、警告句里的关键词不算宣称。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import selfcheck  # noqa: E402


class PublicClaimsTest(unittest.TestCase):
    def setUp(self):
        self._orig = selfcheck.PUBLIC_DOCS
        # 不用 tempfile：Windows 沙箱里临时目录的 chmod/清理会 PermissionError（WinError 5）。
        base = ROOT / "data" / "tmp"
        base.mkdir(parents=True, exist_ok=True)
        self.path = base / "_selfcheck_probe.md"

    def tearDown(self):
        selfcheck.PUBLIC_DOCS = self._orig
        self.path.unlink(missing_ok=True)

    def _run(self, text: str):
        self.path.write_text(text, encoding="utf-8")
        selfcheck.PUBLIC_DOCS = [self.path]
        c = selfcheck.Checker()
        selfcheck.check_public_claims(c)
        return c.rows

    def test_bare_sister_number_is_flagged(self):
        rows = self._run("全部 6 份合同，准确率 91.7%，召回 100%。\n")
        self.assertFalse(rows[0][1], "裸引姊妹数字必须报错")

    def test_qualified_sister_number_passes(self):
        rows = self._run("下表出自姊妹实现，本仓库未复现。\n\n| 全部 6 份 | 24 | 91.7% |\n")
        self.assertTrue(rows[0][1], "上文已标明归属时，表格行不该报错")

    def test_warning_sentence_is_not_a_claim(self):
        rows = self._run("- 「用户表示感兴趣」不等于付费或 PMF。\n")
        self.assertTrue(rows[1][1], "警告句不应被当成宣称")

    def test_real_claim_is_flagged(self):
        rows = self._run("产品已上线运行，客户在使用。\n")
        self.assertFalse(rows[1][1], "无证据的用户宣称必须报错")


class DemoFactsTest(unittest.TestCase):
    """演示稿数字必须等于实跑数字；这条检查本身也得能红。"""

    def test_current_demo_matches(self):
        c = selfcheck.Checker()
        selfcheck.check_demo_facts(c)
        self.assertTrue(c.rows[0][1], c.rows[0][2])

    def test_stale_demo_is_flagged(self):
        c = selfcheck.Checker()
        selfcheck.check_demo_facts(c, demo_text="8 条命中，商务层 3 条。")
        self.assertFalse(c.rows[0][1], "过时数字必须报错")


class LandingClaimsTest(unittest.TestCase):
    GOOD = ('<b>65% \u2192 100%</b><span>\u7cbe\u786e\u7387\uff1a\u89c4\u5219\u6863 \u2192 \u52a0\u6a21\u578b\u590d\u6838</span>'
            '\u8bc4\u6d4b\u6307\u6807\u6765\u81ea 2 \u4efd\u5408\u540c\u4e0a\u7684 13 \u6761\u4eba\u5de5\u81ea\u6807\u6ce8'
            '\u4e0d\u6784\u6210\u6cd5\u5f8b\u610f\u89c1 \u65e0\u771f\u5b9e\u7528\u6237\u9a8c\u8bc1 \u65e0\u4eba\u5de5\u901a\u8bfb\u57fa\u7ebf')

    def test_good_landing_passes(self):
        c = selfcheck.Checker()
        selfcheck.check_landing_claims(c, html=self.GOOD)
        self.assertTrue(all(r[1] for r in c.rows), [r for r in c.rows if not r[1]])

    def test_mislabeled_metric_and_inflated_sample_are_flagged(self):
        c = selfcheck.Checker()
        bad = ('<b>65% \u2192 100%</b><span>\u7cbe\u4fee\u540e\u6761\u6b3e\u53ec\u56de\u7387</span>'
               '\u8bc4\u6d4b\u6307\u6807\u6765\u81ea 13 \u4efd\u4eba\u5de5\u6807\u6ce8\u5408\u540c')
        selfcheck.check_landing_claims(c, html=bad)
        failed = "".join(r[0] for r in c.rows if not r[1])
        self.assertIn("\u6307\u6807\u6807\u6ce8", failed)
        self.assertIn("\u6837\u672c\u6570", failed)

    def test_missing_disclaimer_is_flagged(self):
        c = selfcheck.Checker()
        selfcheck.check_landing_claims(c, html=self.GOOD.replace("\u4e0d\u6784\u6210\u6cd5\u5f8b\u610f\u89c1", ""))
        self.assertFalse(c.rows[2][1], "页脚没免责必须报错")


class DeployHygieneTest(unittest.TestCase):
    def test_deploy_script_must_exclude_local_db(self):
        """本地库含 pw_hash 与合同原文，部署包不许带走。"""
        src = (selfcheck.ROOT / "scripts" / "deploy_aliyun.py").read_text(encoding="utf-8")
        self.assertIn("data/clauseguard.db", src)
        self.assertIn("data/tmp", src)


class HygieneRegexTest(unittest.TestCase):
    def test_root_raw_is_forbidden(self):
        self.assertTrue(selfcheck.FORBIDDEN_TRACKED.search("raw/xhs-note.html"))

    def test_eval_samples_are_allowed(self):
        """data/contracts/raw/ 是评测样本，本来就该入库，不能误伤。"""
        self.assertFalse(selfcheck.FORBIDDEN_TRACKED.search("data/contracts/raw/zoom-terms.txt"))

    def test_cookies_and_internal_notes_are_forbidden(self):
        for p in ("xhs_login.py", ".xhs-state.json", "docs/09-跨会话对齐（内部）.md",
                  "data/contracts_lead/gold.jsonl", "config.local.json", ".env"):
            self.assertTrue(selfcheck.FORBIDDEN_TRACKED.search(p), p)


class ProdCheckContractTest(unittest.TestCase):
    """prod_check 的意义就是盯住历史上真出过的那几条旧文案，不许被顺手删掉。"""

    def test_forbidden_patterns_cover_known_incidents(self):
        import prod_check
        joined = "".join(prod_check.FORBIDDEN_IN_LANDING)
        for bad in ("13 份人工标注", "精修后条款召回率", "≈19s"):
            self.assertIn(bad, joined, bad)

    def test_required_patterns_cover_fixes(self):
        import prod_check
        joined = "".join(prod_check.REQUIRED_IN_LANDING)
        self.assertIn("精确率", joined)
        self.assertIn("不构成法律意见", prod_check.REQUIRED_IN_APP_JS[0]
                      + "".join(prod_check.REQUIRED_IN_LANDING))


if __name__ == "__main__":
    unittest.main()
