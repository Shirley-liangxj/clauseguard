"""数据说明的口径回归。

为什么要有：这段话是准入材料，被谁顺手改软了（删掉“未脱敏”、把“没有私有化”改成“支持私有化”）
就是对外承诺事故。所以用测试钉住关键句，而不是靠人记得。
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "web" / "static" / "js" / "app.js").read_text(encoding="utf-8")
DOC = (ROOT / "docs" / "44-数据与合规说明.md").read_text(encoding="utf-8")


class DataCopyTest(unittest.TestCase):
    def test_settings_page_states_boundaries(self):
        for phrase in ("数据怎么走", "未自动脱敏", "不发整份合同", "没有私有化一体包"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, APP_JS)

    def test_doc_keeps_honest_limits(self):
        for phrase in ("未脱敏", "私有化", "不要写“符合等保”", "尚未验证"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, DOC)

    def test_doc_does_not_claim_certification(self):
        self.assertNotIn("符合等保", DOC.replace("不要写“符合等保”", ""))


if __name__ == "__main__":
    unittest.main()
