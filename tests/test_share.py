"""只读分享：token 随机、拿 token 能读、但不是本人不能签发。"""
import gc
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TMP = ROOT / "data" / "tmp"
TEST_DB = TMP / "_share_test.db"


class ShareTokenTest(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        self._old = store.DB_PATH
        store.DB_PATH = TEST_DB
        store.init_db()
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO users (id,email,name,pw_hash,created_at) VALUES (?,?,?,?,?)",
                ("u_share", "share@example.com", "分享测试", "x", 0),
            )
        self.rid = store.save_review("u_share", {
            "title": "分享测试合同", "report": {"total": 1, "findings": [{"rule_id": "R01"}]},
            "items": [{"rule_id": "R01", "kept": True, "severity": "high"}],
        })

    def tearDown(self):
        store.DB_PATH = self._old
        gc.collect()
        TEST_DB.unlink(missing_ok=True)

    def test_token_is_long_random_urlsafe(self):
        a = store.create_share_token(self.rid, "u_share")
        b = store.create_share_token(self.rid, "u_share")
        self.assertTrue(a and b)
        self.assertGreaterEqual(len(a), 32)
        self.assertNotEqual(a, b)
        self.assertNotIn("/", a)
        self.assertNotIn("+", a)

    def test_token_reads_report_without_user(self):
        token = store.create_share_token(self.rid, "u_share")
        r = store.get_review_by_token(token)
        self.assertIsNotNone(r)
        self.assertEqual(r["id"], self.rid)
        self.assertEqual(r["title"], "分享测试合同")
        self.assertEqual(r["report"]["total"], 1)
        self.assertEqual(r["items"][0]["rule_id"], "R01")

    def test_unknown_token_returns_none(self):
        self.assertIsNone(store.get_review_by_token("nope-not-a-token"))

    def test_cannot_share_other_users_review(self):
        self.assertIsNone(store.create_share_token(self.rid, "someone_else"))
        self.assertIsNone(store.get_review_by_token(""))


if __name__ == "__main__":
    unittest.main()
