"""合同状态机：open → negotiating → signed（signed 是终态）。

T-003 M1 的验收点在这里：状态只能单向推进，不能跳步、不能回退；
条款级的 dismissed 不是合同状态，更不能直接变成 signed。
"""
import gc
import pathlib
import sqlite3
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TMP = ROOT / "data" / "tmp"
TEST_DB = TMP / "_status_test.db"
LEGACY_DB = TMP / "_status_legacy.db"


class ReviewStatusTest(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        # sqlite 连接在 GC 前会占着文件句柄，Windows 上直接 unlink 会 WinError 32
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        self._old = store.DB_PATH
        store.DB_PATH = TEST_DB
        store.init_db()
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO users (id,email,name,pw_hash,created_at) VALUES (?,?,?,?,?)",
                ("u_status", "status@example.com", "状态测试", "x", 0),
            )
        self.rid = store.save_review("u_status", {
            "title": "状态测试合同", "report": {},
            "items": [{"rule_id": "R01", "kept": True}],
        })

    def tearDown(self):
        store.DB_PATH = self._old
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        LEGACY_DB.unlink(missing_ok=True)

    def status(self):
        return store.get_review(self.rid, "u_status")["status"]

    def test_new_review_starts_open(self):
        self.assertEqual(self.status(), "open")

    def test_forward_path_open_negotiating_signed(self):
        ok, why = store.set_review_status(self.rid, "negotiating", "u_status")
        self.assertTrue(ok, why)
        self.assertEqual(self.status(), "negotiating")
        ok, why = store.set_review_status(self.rid, "signed", "u_status")
        self.assertTrue(ok, why)
        self.assertEqual(self.status(), "signed")

    def test_cannot_skip_open_to_signed(self):
        ok, why = store.set_review_status(self.rid, "signed", "u_status")
        self.assertFalse(ok)
        self.assertIn("open → negotiating → signed", why)
        self.assertEqual(self.status(), "open")

    def test_signed_is_terminal(self):
        store.set_review_status(self.rid, "negotiating", "u_status")
        store.set_review_status(self.rid, "signed", "u_status")
        for target in ("negotiating", "open", "signed"):
            ok, _ = store.set_review_status(self.rid, target, "u_status")
            self.assertFalse(ok, f"signed 后不应还能变成 {target}")

    def test_dismissed_is_not_a_contract_status(self):
        ok, why = store.set_review_status(self.rid, "dismissed", "u_status")
        self.assertFalse(ok)
        self.assertIn("无效的合同状态", why)

    def test_dismissed_row_cannot_be_signed(self):
        """历史脏库里如果真有 status=dismissed，状态机也不放行到 signed。"""
        c = sqlite3.connect(LEGACY_DB)
        c.execute("CREATE TABLE reviews (id TEXT PRIMARY KEY, user_id TEXT, status TEXT)")
        c.execute("INSERT INTO reviews VALUES ('legacy', 'u_status', 'dismissed')")
        c.commit()
        c.close()
        old = store.DB_PATH
        store.DB_PATH = LEGACY_DB
        try:
            ok, why = store.set_review_status("legacy", "signed", "u_status")
        finally:
            store.DB_PATH = old
        self.assertFalse(ok)
        self.assertIn("open → negotiating → signed", why)

    def test_check_constraint_rejects_dismissed(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with store.connect() as conn:
                conn.execute("UPDATE reviews SET status = 'dismissed' WHERE id = ?", (self.rid,))

    def test_list_reviews_exposes_status(self):
        store.set_review_status(self.rid, "negotiating", "u_status")
        row = store.list_reviews("u_status")[0]
        self.assertEqual(row["status"], "negotiating")

    def test_other_user_cannot_advance(self):
        ok, why = store.set_review_status(self.rid, "negotiating", "someone_else")
        self.assertFalse(ok)
        self.assertEqual(why, "审查记录不存在")
        self.assertEqual(self.status(), "open")


class LegacyAcceptedMigrationTest(unittest.TestCase):
    """旧库 status 列 CHECK 还写着 accepted 时，重建表并把值迁成 negotiating。"""

    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        gc.collect()
        LEGACY_DB.unlink(missing_ok=True)
        c = sqlite3.connect(LEGACY_DB)
        c.executescript("""
        CREATE TABLE reviews (
            id TEXT PRIMARY KEY, user_id TEXT, title TEXT NOT NULL, vendor TEXT,
            source TEXT, doc_type TEXT, chars INTEGER, verdict TEXT,
            risk_score INTEGER, total INTEGER, high INTEGER, mid INTEGER, low INTEGER,
            mode TEXT, elapsed_ms INTEGER,
            status TEXT NOT NULL DEFAULT 'open'
                   CHECK (status IN ('open', 'accepted', 'signed')),
            text TEXT, report TEXT, created_at REAL NOT NULL
        );
        INSERT INTO reviews (id,title,status,created_at)
        VALUES ('old', '旧合同', 'accepted', 0);
        """)
        c.commit()
        c.close()
        self._old = store.DB_PATH
        store.DB_PATH = LEGACY_DB

    def tearDown(self):
        store.DB_PATH = self._old
        gc.collect()
        LEGACY_DB.unlink(missing_ok=True)

    def test_init_db_renames_accepted_to_negotiating(self):
        store.init_db()
        with store.connect() as conn:
            row = conn.execute("SELECT status FROM reviews WHERE id = 'old'").fetchone()
            sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE name = 'reviews'").fetchone()["sql"]
        self.assertEqual(row["status"], "negotiating")
        self.assertNotIn("'accepted'", sql)


if __name__ == "__main__":
    unittest.main()
