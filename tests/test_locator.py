import unittest

from src.locator import locate
from tests.fixtures_contracts import CONTRACTS
from src.detector import detect


class LocatorTest(unittest.TestCase):
    def test_chinese_clause_number(self):
        text = "第一条 定义\n第二条 付款\n第五条 自动续约\n乙方应在到期前通知。"
        got = locate(text, text.index("乙方应在"))
        self.assertEqual(got["clause"], "第五条")

    def test_decimal_number(self):
        text = "3.1 服务范围\n3.2 服务水平\n5.2 解除\n任一方可解除。"
        self.assertEqual(locate(text, text.index("任一方"))["clause"], "5.2")

    def test_no_number_returns_empty(self):
        self.assertEqual(locate("就是一段没有编号的文字", 6)["clause"], "")

    def test_offset_preserved(self):
        self.assertEqual(locate("第1条 内容", 4)["offset"], 4)

    def test_fixtures_all_have_locator(self):
        for name, (text, _) in CONTRACTS.items():
            for f in detect(text):
                with self.subTest(contract=name, rule=f["rule_id"]):
                    self.assertIn("locator", f)
                    self.assertGreaterEqual(f["locator"]["offset"], 0)


if __name__ == "__main__":
    unittest.main()
